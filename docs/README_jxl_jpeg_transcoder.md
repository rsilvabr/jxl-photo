# jxl_jpeg_transcoder.py

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

*This page is about the menu and the scripts. Using the window? [Find by task](README.md#i-want-to) leads to its pages.*

The JPEG, PNG and JXL script. It keeps a JPEG as a JXL that rebuilds the very same file (lossless, 12 to 20 % smaller), converts PNGs and JPEGs to lossy JXL, and decodes JXLs to JPEG or PNG, with colour conversion, resizing and sharpening when you ask for them.

This page is the reference: every setting, every option and the rules the script follows. To do a job, start with [keep JPEGs as JXL and get them back](guide_jpeg_archive.md) or [make JPEG and PNG copies](guide_copies.md). The wizard runs this script for those jobs ([the wizard](README_jxl_tools.md)). Every setting and option of the four scripts, with its default, is in [settings and options](settings.md).

The script chooses the operation from the file:

- **JPEG** becomes a lossless JXL.
- **JXL with a `jbrd` box** (a JPEG archive) becomes the original JPEG again, byte for byte.
- **JXL without one** (a master from the TIFF encoder, say) is decoded to a new JPEG or PNG, lossy.
- **PNG** becomes a JXL, lossy or lossless.

**On this page:** [At a glance](#at-a-glance) · [Settings](#settings) · [Options](#options) · [Output modes](#output-modes) · [Auto-detection](#how-auto-detection-works) · [JXL to JPEG](#a-jxl--jpeg-or-8-bit-png-conversion-never-deletes-the-jxl) · [Rotated JPEGs](#a-jxl-made-from-a-rotated-jpeg) · [Before a delete](#what-this-script-proves-before-it-deletes) · [Repair](#repairing-broken-jpeg-reconstruction---repair-jbrd) · [Existing outputs](#existing-outputs-and---provenance) · [Sync](#smart-sync-mode---sync) · [Colour](#icc-color-management) · [Resize and sharpen](#resized-and-sharpened-derivatives---resize-long-short-percent---sharpen) · [MD5](#md5-verification-transcode-only) · [Technical details](#technical-details) · [Performance](#performance) · [Exit codes and logs](#exit-codes-logs-and-serve-mode)

## At a glance

```
Python 3.9+, pip install pillow
cjxl, djxl   libjxl release (jxl-x64-windows-static: a .7z from 0.13.0, a .zip before)
exiftool     https://exiftool.org (12.71 or newer)
magick       ImageMagick: colour conversion, resize, sharpening, a JPEG turned back to its rotation
```

The lossless JPEG and JXL path needs no ImageMagick. Download, PATH and checks: [install.md](install.md); the same tools serve all four scripts.

```powershell
# JPEG to JXL, lossless, next to the JPEG
py jxl_jpeg_transcoder.py "D:\Photos\Wedding 2024 [final]\IMG_0001.jpg"

# JXL back to the original JPEG (bit for bit, when the JXL holds a jbrd box)
py jxl_jpeg_transcoder.py "D:\Photos\Wedding 2024 [final]\IMG_0001.jxl"

# A whole tree, in place, both directions as the files call for
py jxl_jpeg_transcoder.py "D:\Photos\Wedding 2024 [final]" --mode 8

# A master JXL to a 16-bit PNG, and to a 2048 px sRGB JPEG
py jxl_jpeg_transcoder.py "D:\Photos\master.jxl" --force-convert --format png
py jxl_jpeg_transcoder.py "D:\Photos\master.jxl" --force-convert --to-srgb --resize-long 2048 --sharpen screen --quality 92

# Only what changed since the last run
py jxl_jpeg_transcoder.py "D:\Photos" --mode 8 --sync
```

`--force-convert` matters for a JXL that holds a `jbrd` box: on a single such file the script recovers the JPEG and ignores `--format`, `--bit-depth`, `--to-srgb` and `--icc-profile` with a warning. A JXL from the TIFF encoder has no such box and converts without it.

## Settings

The settings at the top of the script. A flag wins over a setting for one run; the settings file (`overlay`) changes a setting for every run without editing the script: [three ways to change a setting](settings.md#three-ways-to-change-a-setting). **safety** settings are never read from that file ([safety settings](settings.md#safety-settings)); `script` ones are edited only in the script. The defaults are the ones in the script with no settings file.

### Modes and defaults

| Setting | Default | Flag | Where | What it does |
|---|---|---|---|---|
| `TRANSCODE_DEFAULT_MODE` | `0` | `--mode` | script | Mode used when `--mode` is not given, for the lossless transcode |
| `CONVERT_DEFAULT_MODE` | `0` | `--mode` | script | The same, for the lossy convert path |

### Quality and encoding

| Setting | Default | Flag | Where | What it does |
|---|---|---|---|---|
| `CJXL_EFFORT` | `7` | `--effort` | overlay | cjxl effort, 1 to 10: file size and time, not quality. 7 is right for JPEGs; 9 or 10 is much slower for little gain |
| `CJXL_BUFFERING` | `None` | none | overlay | cjxl buffering for lossy pixel encodes (libjxl 0.12 or later); `None` leaves cjxl's own level. 0 gives files about 1.2 % smaller and about 6 times slower on large images |
| `JPEG_DEFAULT_QUALITY` | `95` | `--quality` | overlay | Quality, 1 to 100, of a JPEG written from a JXL by the lossy path |
| `PNG_DEFAULT_BIT_DEPTH` | `16` | `--bit-depth` | overlay | Depth of a PNG written from a JXL: the ceiling for a master deeper than 8 bits. An 8-bit master gives an 8-bit PNG unless `--bit-depth` is typed |
| `FORCE_CONTAINER_FOR_LOSSY` | `True` | none | overlay | A lossy JPEG to JXL (distance above 0) is written in the container format, which ExifTool needs to write its metadata and IrfanView needs to show the EXIF. A PNG's JXL always gets it |
| `COMPRESS_METADATA_BOXES` | `False` | `--compress-metadata` | overlay | JPEG/PNG to JXL (lossless and lossy): store the copied EXIF and XMP Brotli-compressed (a few KB smaller per photo) instead of plain; IrfanView then shows no EXIF |
| `JPEG_ORIENTATION` | `"original"` | `--jpeg-orientation` | overlay | A JPEG made from the JXL of a rotated JPEG: `"original"` (as the camera wrote it) or `"upright"` ([the section below](#a-jxl-made-from-a-rotated-jpeg)) |

### Deleting, checking and repair

| Setting | Default | Flag | Where | What it does |
|---|---|---|---|---|
| `DELETE_SOURCE` | `False` | `--delete-source` | **safety** | Delete each source after a verified conversion, in every mode; irreversible |
| `DELETE_SKIPPED` | `False` | `--delete-skipped` | **safety** | With a delete: also delete sources whose output already exists and proves itself |
| `ON_IMPERFECT` | `"list"` | `--on-imperfect` | script | A JPEG or PNG that does not become a perfect JXL: `list` names it; `complete` also sends the original into the JXL's folder when part of the picture is left out (a gain map, a Motion Photo) or there is no JXL; `all` also when only metadata is left out. Always copied: the source stays, also in a run that deletes ([the complete destination](guide_complete_destination.md)) |
| `DELETE_CONFIRM` | `True` | `--delete-confirm-off` | **safety** | Ask before deleting; the flag is for programs that already asked |
| `DELETE_SOURCE_REQUIRE_MD5` | `True` | none | **safety** | JPEG to JXL: delete a JPEG only when its `checksums.md5` line exists. `False` relies on the reconstruction alone; the recovery direction always needs the line |
| `VERIFY_LOSSY_MIN_MEAN_RATIO` | `0.7` | none | **safety** | JPEG or PNG to a lossy JXL, before the source is deleted: the JXL's decoded mean over the source's must stay within this factor in both directions |
| `VERIFY_LOSSY_MIN_PSNR` | `25.0` | none | **safety** | The same check: the lowest PSNR in dB that still counts as the same picture; above distance 1 it is 18 dB at most (the encoder's floor by distance does not apply here). A lossless JXL must give the same pixels |
| `STORE_MD5` | `True` | `--no-md5` | **safety** | Write each archived JPEG's MD5, and the JXL's own, to `checksums.md5` |
| `PROVENANCE_CHECK` | `"path"` | `--provenance` | **safety** | How an existing output is matched to its source: `"path"` or `"content"`; this script has no `adopt` |
| `OVERWRITE_GUARD` | `True` | `--no-overwrite-guard` | **safety** | Refuse to overwrite an output whose marker names another source |
| `NEW_EXPORT` | `"refuse"` | `--new-export` | **safety** | JPEG to JXL without loss: a JPEG exported again, where its JXL is the exact archive of the export before it. `"refuse"` keeps that JXL (exit 1), `"replace"` sets it aside whole and puts the new one in its place, only when capture time, size in pixels and scene are the same ([the rule](behavior_and_limitations.md#a-jpeg-exported-again)) |
| `UNDATED_OTHER_SCENE` | `"refuse"` | `--undated-other-scene` | **safety** | A JPEG or PNG converted by its pixels, or a JXL decoded to a 16-bit PNG, in a run that deletes: an existing output that is not proven to hold its source's photo, where no camera wrote the capture time of both (scans). `"refuse"` keeps both (exit 1), `"replace"` writes over the older one and names it in the log ([the rule](behavior_and_limitations.md#another-photo-of-the-same-name)). Not the lossless route: its checksum refuses any other JPEG |
| `AUTO_REPAIR_JBRD` | `False` | `--auto-repair-jbrd` | **safety** | When a JXL no longer rebuilds its JPEG, decode from a repaired copy; the JXL is never changed |

### Folders and names

How each mode uses these names is in [folder names per script](modes.md#folder-names-per-script).

| Setting | Default | Flag | Where | What it does |
|---|---|---|---|---|
| `CONVERTED_JXL_FOLDER` | `"converted_jxl"` | none | overlay | Mode 1 and 3: the subfolder for JXLs (also the lossy convert's) |
| `RECOVERED_JPEG_FOLDER` | `"recovered_jpeg"` | none | overlay | Mode 1 and 3: the subfolder for JPEGs and PNGs made from a JXL |
| `JXL_SIBLING_FOLDER` | `"JXL_jpeg"` | none | overlay | Mode 5: the sibling folder for JXLs |
| `JPEG_SIBLING_FOLDER` | `"JPEG_recovered"` | none | overlay | Mode 5: the sibling folder for JPEGs |
| `JPEG_SUFFIX_TO_REPLACE` | `"JPEG"` | none | overlay | Mode 4, encode: the word in a JPEG folder's name that `JXL_SUFFIX_REPLACE` replaces |
| `JXL_SUFFIX_REPLACE` | `"JXL"` | none | overlay | Mode 4, encode: the word that takes its place |
| `JXL_SUFFIX_TO_REPLACE` | `"JXL"` | none | overlay | Mode 4, decode: the word in a JXL folder's name that `JPEG_SUFFIX_REPLACE_DEC` replaces |
| `JPEG_SUFFIX_REPLACE_DEC` | `"JPEG_recovered"` | none | overlay | Mode 4, decode: the word that takes its place |
| `EXPORT_MARKER` | `"_EXPORT"` | `--export-marker` | overlay | Folder name that anchors modes 6 and 7 |
| `EXPORT_JXL_FOLDER` | `"JXL_jpeg"` | none | overlay | Modes 6 and 7, encode: the folder made under the marker |
| `EXPORT_JPEG_FOLDER` | `"JPEG_recovered"` | `--export-jpeg-folder` | overlay | Modes 6 and 7, decode: the folder made under the marker |
| `EXPORT_JPEG_SUBFOLDER` | `""` | `--export-subfolder` | overlay | Mode 7: only files in this subfolder of the marker folder; empty means all |
| `CONVERT_OUTPUT_FOLDER` | `""` | `--output-name` | overlay | Modes 1 and 3 of the lossy convert path: the output folder's name. Empty uses the direction's own folder, `converted_jxl` (`CONVERTED_JXL_FOLDER`) for a JXL written and `recovered_jpeg` (`RECOVERED_JPEG_FOLDER`) for a JPEG or PNG ([output modes](#output-modes)) |
| `CONVERT_OUTPUT_SUFFIX` | `""` | `--output-suffix` | overlay | Mode 2 of the lossy convert path: write to `<folder><suffix>` sibling folders; empty writes flat |

### Paths, staging, tools and timeouts

| Setting | Default | Flag | Where | What it does |
|---|---|---|---|---|
| `TEMP_DIR` | `None` | none | overlay | Folder for small temporary files; `None` is the system's. No `%` in its path ([why](behavior_and_limitations.md#no--in-the-temp-folder)) |
| `TEMP2_DIR` | `None` | `--staging` | overlay | Staging folder: outputs are written there and moved to their destination |
| `VERIFY_STAGING_COPY` | `True` | none | overlay | A move out of staging to another drive is read back and compared (size and MD5) in every run; `False` only in a run that deletes, where it always runs |
| `CODEC_TIMEOUT` | `900` | none | overlay | Seconds allowed for one cjxl, djxl or magick call; a timeout is an error for that file |
| `EXIFTOOL_TIMEOUT` | `900` | none | overlay | Seconds allowed for one per-file ExifTool call (the codec's timeout unless changed) |
| `EXIFTOOL_STAY_OPEN` | `True` | none | overlay | Windows: keep ExifTool open and send it each file's commands instead of starting it each time |
| `EXIFTOOL_BATCH_STALL` | `180` | none | overlay | Planning reads (up to 400 files per call): stop a batch when ExifTool has printed nothing for this many seconds |
| `EXIFTOOL_BATCH_TIMEOUT` | `1800` | none | overlay | Planning reads: stop a batch after this many seconds in all |

## Options

```
py jxl_jpeg_transcoder.py <input> [output] [options]
```

`input` is a file or a folder; `output` is a folder, honoured in modes 0 and 2 only (in any other mode the script says it ignores it). Options are written in full; an abbreviation is refused. What each costs in time and what turning one off risks: [speed and checks](speed_and_checks.md).

### Which operation

| Option | Default | What it does |
|---|---|---|
| `--force-transcode` | off | Lossless route: JPEG to JXL, and JXL to JPEG for a JXL with a `jbrd` box. On a folder it only encodes; add `--decode` to recover |
| `--force-convert` | off | Lossy route: re-encode pixels, with colour support, whatever the file |
| `--decode` | off | Decode direction for JXL files. Without `--force-convert` it is the bit-exact recovery: on a folder every JXL is taken, and one without a `jbrd` box (a master, a lossy JXL) is an error for that file, not skipped; add `--force-convert` to make new JPEGs or PNGs of those. A single file must be a `.jxl` (else exit 1) |
| `--from-jxl` | off | Auto mode: take only `.jxl` files; JPEGs and PNGs are left alone |
| `--from-jpeg` | off | Leave the PNGs out. With `--force-convert` only JPEGs are converted; in auto mode the JPEGs are archived and the JXLs still decoded as usual |
| `--format` | `jpeg` | What a JXL decodes to on the lossy route: `jpeg` (or `jpg`) or `png`. `--format jpeg --bit-depth 16` writes a PNG: a JPEG has no 16 bits |
| `--quality` | `95` | JPEG quality, 1 to 100 (another value exits 2). No effect on a bit-exact recovery: the original is rebuilt, nothing is encoded |
| `--bit-depth` | the master's | PNG only, 8 or 16: 8 for an 8-bit master, else `PNG_DEFAULT_BIT_DEPTH` |
| `--distance` | `1.0` | Lossy encode of a JPEG or PNG to JXL, 0 to 25 (another value exits 2). 0 is lossless: on a JPEG it writes a `jbrd` archive recorded in `checksums.md5` like the lossless transcode |
| `--effort` | `7` | cjxl effort, 1 to 10 |

### Where outputs go and what exists already

| Option | Default | What it does |
|---|---|---|
| `--mode` | `TRANSCODE_DEFAULT_MODE` or `CONVERT_DEFAULT_MODE` (both 0) | Output mode 0 to 8 ([output modes](#output-modes), [modes.md](modes.md#the-modes-at-a-glance)) |
| `--export-marker` | `EXPORT_MARKER` | Folder name that anchors modes 6 and 7; matched case-insensitively on names that start or end with it. An empty value exports nothing |
| `--export-subfolder` | `EXPORT_JPEG_SUBFOLDER` | Mode 7: only this subfolder of the marker folder |
| `--link leave LINK PLACE` | none | Modes 6 and 7: leave this link out, so that it no longer ends the run with exit code 1. May be given several times. [Links in the library](modes.md#modes-6-and-7) |
| `--links FILE` | none | The same for many links: a JSON file with the answers |
| `--export-jpeg-folder` | `EXPORT_JPEG_FOLDER` | Modes 6 and 7, JXL to JPEG or PNG: the folder made under the marker. One plain folder name, not the marker or the subfolder |
| `--output-name` | `CONVERT_OUTPUT_FOLDER` (`""`) | Modes 1 and 3 of the convert path: the subfolder's name, taken as typed; when neither the flag nor the setting gives one, `converted_jxl/` or `recovered_jpeg/` ([output modes](#output-modes)) |
| `--output-suffix` | `CONVERT_OUTPUT_SUFFIX` | Mode 2 of the convert path: `<folder><suffix>` sibling folders instead of flat output |
| `--keep-folders` | off | Mode 2 with an output folder: each output goes into the same subfolder there, not all into one folder. Refused in other modes, with a delete and with an output folder inside the input. [Keeping the subfolders](modes.md#keeping-the-subfolders-in-mode-2) |
| `--rename-from`, `--rename-to` | empty | Replace the first occurrence of a literal text in each output file's name (not the extension; not a pattern). Convert path only: the lossless transcode warns and ignores them |
| `--overwrite` | off | Overwrite existing outputs. An existing file that is provably another source's is still refused |
| `--sync` | off | Redo an output only when its source is newer. Wins over `--overwrite` if both are given |
| `--staging` | `TEMP2_DIR` | Staging folder. Refused (exit 2) when it, or `TEMP_DIR`, is inside the input folder |
| `--clean-staging` | off | First delete leftovers of earlier runs from the staging folder: only files this tool wrote, never a subfolder, nothing touched in the last hour; nothing while another run uses the folder; never in a dry run |
| `--provenance` | `PROVENANCE_CHECK` (`path`) | `path` compares the recorded location, `content` also accepts the same source bytes. Applies when an existing output is about to be overwritten or a source deleted (details below). **There is NO `adopt` here:** an output written before the markers existed carries no record, and the lossy directions cannot prove after the fact which source made it, so such outputs are refused in modes 2, 4, 5, 6 and 7 with a delete; use a mode that keeps the folder structure (0, 1, 3 or 8) for them |
| `--no-overwrite-guard` | off (guard on) | Overwrite an output whose marker names another source, logging each; for libraries whose folders get renamed and whose sources are never deleted. Refused with `--delete-source` (exit 2). Still refused: a JPEG archive of another JPEG, a recovered JPEG that does not match its line. [Why](behavior_and_limitations.md#renamed-folders-and-the-overwrite-guard) |
| `--new-export {refuse,replace}` | `refuse` | JPEG to JXL without loss only. A JPEG that was exported again, where its JXL is the exact archive of the export before it: refused as another JPEG's (exit 1), or, with `replace` and when capture time, size in pixels and scene are the same, the old JXL is moved whole into the folder `jxl-photo set aside` on the same drive and the new one takes its place. Refused beside `--delete-source` (exit 2). [The rule](behavior_and_limitations.md#a-jpeg-exported-again) |
| `--new-export-yes N` | none | Beside `--new-export replace`, typed by hand: ten or more JXLs, and over half of those there are, are not replaced at once; the run names their number, and N says yes to as many. [The rule](behavior_and_limitations.md#a-jpeg-exported-again) |
| `--undated-other-scene {refuse,replace}` | `refuse` | Only with `--delete-source` and `--force-convert` (or auto mode's PNGs), a decode to PNG included, and only where no camera wrote the capture time of both the file and the existing output (scans): one that is not [proven to hold the same photo](behavior_and_limitations.md#what-proves-that-an-output-is-this-photos) is refused (both files stay, exit 1) or written over and named in the log. Two different capture times are refused with either |

### Colour, resize and sharpening

These write a derivative: [what that means](README_jxl_recompressor.md#derivatives-colour-conversion-resize-and-sharpening), and the transcoder's own rules [below](#resized-and-sharpened-derivatives---resize-long-short-percent---sharpen).

| Option | Default | What it does |
|---|---|---|
| `--icc-profile` | none | Convert a JPEG or PNG made from a JXL to a profile: a file, or `sRGB` or `AdobeRGB` (any case; `adobe` and `adobergb1998` also work). Needs ImageMagick. A missing file, and an input or scanner profile with no way back (A2B tables, no B2A), are refused up front (exit 2). Grey images are left alone |
| `--to-srgb` | off | Shortcut for `--icc-profile sRGB` |
| `--resize-long`, `--resize-short`, `--resize-percent` | none | Output long edge, short edge (pixels) or percentage; aspect kept. At most one of the three |
| `--allow-upscale` | off | Let a resize enlarge an image smaller than the target. Without it, `--resize-percent` above 100 is an error |
| `--sharpen` | `none` | `none`, `screen` or `print`: sharpening after the resize, on the Lab L channel only (a grey image directly) |
| `--sharpen-sigma`, `--sharpen-gain`, `--sharpen-threshold` | the preset's | Expert overrides of the preset; only with `--sharpen screen` or `print` (alone they warn and do nothing). Not part of the recipe label: after changing one, redo with `--overwrite` |
| `--jpeg-orientation` | `JPEG_ORIENTATION` | `original` or `upright` ([below](#a-jxl-made-from-a-rotated-jpeg)) |
| `--compress-metadata` | `COMPRESS_METADATA_BOXES` | JPEG/PNG to JXL: Brotli-compress the copied EXIF and XMP |

### Deleting

Nothing is deleted without `--delete-source`; it works in every mode. What each direction proves first: [what this script proves before it deletes](#what-this-script-proves-before-it-deletes).

| Option | Default | What it does |
|---|---|---|
| `--delete-source` | off | Delete the source after a verified conversion. Asks for confirmation ([the confirmation](guide_delete_safely.md#the-confirmation)). Refused for a derivative (resize, sharpening, colour conversion) and for a JXL to JPEG or 8-bit PNG decode |
| `--delete-skipped` | off | With `--delete-source`: also delete sources whose output already exists and proves itself. Alone it deletes nothing and says so |
| `--delete-confirm-off` | off | Skip the confirmation, for programs that already asked |
| `--no-md5` | off | Do not write the JPEG's MD5 line to `checksums.md5` (encode). A later `--delete-skipped` then keeps the JPEG |
| `--no-verify` | off | Do not compare a recovered JPEG with its `checksums.md5` line (decode). A deleting run then keeps the JXL |
| `--on-imperfect` | `ON_IMPERFECT` (`list`) | A JPEG or PNG that does not become a perfect JXL: `list` names it; `complete` also sends the original into the JXL's folder when part of the picture is left out (a gain map, a Motion Photo) or there is no JXL; `all` also when only metadata is left out. Always copied: the source stays, also in a run that deletes. JPEG/PNG to JXL only; refused with a derivative and with `--no-overwrite-guard` |
| `--on-left-out`, `--on-content-out`, `--on-failed` | what `--on-imperfect` says | `list` or `send` for one class: only metadata left out, part of the picture left out, no JXL. [The complete destination](guide_complete_destination.md) |

### Repair

| Option | Default | What it does |
|---|---|---|
| `--repair-jbrd` | off | Audit and repair JPEG archives written by v2.0.0 to v2.0.3; needs djxl 0.12 or later and exits 2 without it. [Below](#repairing-broken-jpeg-reconstruction---repair-jbrd) |
| `--answer OUT` | off | Only with `--repair-jbrd --dry-run`: also writes what is known of each file to OUT (`.jsonl`). For programs. [Below](#repairing-broken-jpeg-reconstruction---repair-jbrd) |
| `--auto-repair-jbrd` | off | On a failed recovery (djxl 0.12 or later), decode from a repaired copy; the JXL is not changed and is never deleted in that run |

### Running

| Option | Default | What it does |
|---|---|---|
| `--workers` | CPU threads, at most 16 | Parallel workers; 0 or less is a usage error (exit 2) |
| `--dry-run` | off | Show what would happen; writes nothing and starts no subprocess. With a delete armed it says `Dry run: --delete-source is ARMED. Up to N source(s) would be deleted` and which gates stand in front of it |
| `--ram`, `--no-ram` | accepted | Accepted for compatibility; no effect. The script picks the route itself ([how](developers/performance_details.md#decodes-that-stay-in-memory)) |
| `--summary-json` | off | Print one `##JXLSUM##` line at the end for a program to read ([summary for programs](automation.md#summary-for-programs)) |
| `--serve` | off | Serve mode, for a program that converts many files one call at a time ([below](#serve-mode)) |
| `--version` | | Print the version and exit |

### Common combinations

```powershell
# Archive the JPEGs of a tree in place; each JPEG is deleted only after its JXL is proven
py jxl_jpeg_transcoder.py "D:\Photos\2024" --mode 8 --from-jpeg --delete-source

# The same run, again, to finish what an interruption left (sources whose JXL exists and proves itself)
py jxl_jpeg_transcoder.py "D:\Photos\2024" --mode 8 --from-jpeg --delete-source --delete-skipped

# Rebuild the original JPEGs of a tree of archives into one folder, bit for bit
py jxl_jpeg_transcoder.py "D:\Photos\2024" --force-transcode --decode --mode 2 "D:\Recovered"

# 2048 px sRGB copies of a folder of masters, into recovered_jpeg\ beside them
py jxl_jpeg_transcoder.py "D:\Masters" --decode --force-convert --to-srgb --resize-long 2048 --sharpen screen --quality 92 --mode 1

# What a run would do, deleting included, without writing anything
py jxl_jpeg_transcoder.py "D:\Photos\2024" --mode 8 --from-jpeg --delete-source --dry-run
```

## Output modes

Modes 0 to 8 are the toolkit's usual nine ([the modes at a glance](modes.md#the-modes-at-a-glance)). In a folder, modes 0 and 1 look only at the folder itself; every other mode walks the subfolders.

**Encode (JPEG to JXL)**

| Mode | Finds files | Writes to | Example |
|---|---|---|---|
| `0` | the folder only | next to the JPEG (or into `output`, flat) | `Trip\a.jpg` to `Trip\a.jxl` |
| `1` | the folder only | `converted_jxl/` inside the folder (`CONVERTED_JXL_FOLDER`) | `Trip\converted_jxl\a.jxl` |
| `2` | all subfolders | one folder, flat: `output`, or the input folder | `Photos\a.jxl` |
| `3` | all subfolders | `converted_jxl/` inside each folder found | `Trip\day1\converted_jxl\a.jxl` |
| `4` | all subfolders | a folder named like the source's, its `JPEG` word replaced by `JXL` | `Export_JPEG\a.jpg` to `Export_JXL\a.jxl` |
| `5` | all subfolders | a sibling folder, `JXL_jpeg/` (`JXL_SIBLING_FOLDER`) | `Trip\JXL_jpeg\a.jxl` |
| `6` | all subfolders, only inside an `_EXPORT` folder | `JXL_jpeg/` under that folder (`EXPORT_JXL_FOLDER`); files outside it are ignored | `shoot\_EXPORT\JXL_jpeg\a.jxl` |
| `7` | the same, only the marker's `--export-subfolder` | the same | `shoot\_EXPORT\JXL_jpeg\a.jxl` |
| `8` | all subfolders | next to each JPEG | `Trip\day1\a.jxl` |

**Decode (JXL to JPEG or PNG)** is the same, with `recovered_jpeg/` (`RECOVERED_JPEG_FOLDER`) in modes 1 and 3, the `JXL` word replaced by `JPEG_recovered` in mode 4 (`Export_JXL` to `Export_JPEG_recovered`), `JPEG_recovered/` as the sibling in mode 5 and under `_EXPORT` in modes 6 and 7. In mode 7 the encode direction's subfolder is never this decode-output folder: the encode direction skips it ([what it leaves out](#what-the-encode-direction-leaves-out)).

- **Mode 2 is flat**: two sources with the same name in different folders land on the same output, and the run stops (exit 2) before writing. With `--delete-source`, modes 2, 4, 5, 6 and 7 also make every existing output prove it came from this source (`--provenance`).
- Mode 4 looks for the word as a whole token in the folder's name (`Export_JPEG` becomes `Export_JXL`). When it is not there the output goes to `<folder>_<word>` and the log says so. Modes 4 and 5 can land outside the input tree for files at its root; the script warns.
- **The lossy convert path** (`--force-convert`, a PNG, a JXL without `jbrd`) uses the same folders in modes 1 and 3: `converted_jxl/` going to JXL, `recovered_jpeg/` coming from it. `--output-name NAME`, or the setting `CONVERT_OUTPUT_FOLDER` for every run, replaces them with a folder of your choice; the flag wins, and an empty setting (the default) keeps the direction's own folder. The name is taken as typed: `--output-name converted` writes to `converted/`. `--output-suffix` is a suffix for a folder name (`<folder><suffix>`) in mode 2, not for file names.
- Modes 6 and 7 need a folder, not a file, and anchor on the first marker match at or below the input folder (else the closest one above): [modes 6 and 7](modes.md#modes-6-and-7).
- `--delete-source` is the "archive and replace" workflow and works in any mode. A lossless delete asks you to type `yes`; a lossy one asks for the current time (HHMM).

### What the encode direction leaves out

The encode direction (JPEG or PNG to JXL) must not archive what this tool or a master made. Three rules do that.

**Copies of a master.** In modes 6 and 7 (mode 7 without a subfolder), a JPEG or PNG carrying `jxlphoto-derived` (a resized or colour-converted export, for instance in `_EXPORT\JPG_web`) is left out: it is a copy, not a photo to archive. The mark is read from the file's own XMP segment, with no ExifTool run, and only for a file the run would write, or when `--delete-source` or `--overwrite` is given, or when another file lands on the same output.

**This tool's decode-output folders** are skipped by the recursive search where the run writes them:

- `recovered_jpeg`, `JPEG_recovered` and `converted`, always;
- a renamed `RECOVERED_JPEG_FOLDER`, `CONVERT_OUTPUT_FOLDER` or `--output-name`, in modes 1 and 3;
- the run's `--export-jpeg-folder`, in modes 6 and 7;
- mode 4's `JPEG_SUFFIX_REPLACE_DEC`, as a token in the folder's name (`shoot JPEG_recovered`, `JPEG_recovered_shoot`).

A name from the settings never hides folders in the other modes. Mode 4's token is not skipped when it is the token the encode direction itself reads (`JPEG_SUFFIX_TO_REPLACE`): with a symmetric setup the JPEG folders are yours.

**Recovered copies in modes 6 and 7.** A renamed `EXPORT_JPEG_FOLDER` is never skipped whole: it may be your own JPEG folder, when a recovery lands back on the originals. Only the files in it that are this tool's recovered copies are left out, and a copy is proven by its content, never by its name:

- a file there whose JXL another file of the run also makes is left out only when it has the very bytes of that other file, or its MD5 is that JXL's line in `checksums.md5` (the archive it was recovered from: an original exported again since then);
- another photo with the same name stays a source, and the run stops on the duplicate output (exit 2) so you can rename one of them; so does a file the run cannot read;
- only the files that share an output are read, once per run (a line every ten seconds says how far it is); a file there with no such twin is archived like any other.

## How auto-detection works

The script reads the extension and, for a JXL, the box chain:

| Input | Detection | Operation | Output |
| --- | --- | --- | --- |
| `.jpg`, `.jpeg`, `.jfif`, `.jpe` | extension | Lossless encode | JXL with a `jbrd` box, 12 to 20 % smaller |
| `.jxl` with a `jbrd` box | box chain read to the end of the file | Lossless decode | The original JPEG |
| `.jxl` without one | box chain | Lossy convert (decode) | A new JPEG or PNG |
| `.png` | extension | Convert | JXL, lossy or modular lossless |

A JXL that cannot be read (held by another program, or gone) is "cannot tell", an error for that file: never the lossy decode of what may be a JPEG archive.

**In a folder**, every file is routed on its own: JPEGs are encoded, JXLs with `jbrd` are recovered, JXLs without are converted, PNGs are encoded. A mixed archive is handled in one pass. With a colour conversion, a resize or sharpening, every JXL is decoded and re-encoded, `jbrd` ones included, and one log line says how many carried a JPEG reconstruction (a derivative cannot be a bit-exact recovery).

**A deleting run works in one direction.** With `--delete-source`, a folder run in auto mode converts only JPEGs and PNGs and leaves every JXL untouched, saying how many it left. To decode JXLs and delete them, add `--from-jxl` (every JXL, lossy ones converted) or `--decode` (the lossless recovery: a JXL without `jbrd` is then an error for that file). Without this rule a deleting run decoded each lossy master to a JPEG and deleted it, and the next run turned the JXLs it had just written back into JPEGs. For the same reason:

- a JXL this tool converted from a PNG or JPEG of the same run (its `jxlphoto-src` names that file) is left as it is, not decoded back;
- mode 3 does not decode the archives in its own `converted_jxl` folders while the run encodes too;
- `photo.jpeg` next to its archive is up to date both ways: the recovery is never written again as `photo.jpg`.
- A recovered JPEG is always named `<stem>.jpg`, whatever its original's extension (`.JPG`, `.jpeg`): the bytes are the original's, the name's extension is not kept. `checksums.md5` still names the original file.

**Overrides.**

- `--force-transcode` on a JPEG-named file that is not a JPEG (a PNG saved as `.jpg`) fails: cjxl would encode its pixels lossily, so the script refuses the result, writes no JXL and keeps the file. Use `--force-convert` for it.
- On a JXL without `jbrd`, `--force-transcode` is an error for that file, never a lossy decode labelled lossless.
- `--quality` has no effect on a JXL with `jbrd`: djxl rebuilds the JPEG, nothing is encoded.

## A JXL → JPEG or 8-bit PNG conversion never deletes the JXL

A JPEG decoded from a JXL, or an 8-bit PNG, is not a copy of the master: fewer bits, often a lossy JPEG of a lossless 16-bit master. `--force-convert --decode` to JPEG (or `--format png --bit-depth 8`) with `--delete-source` is refused at startup (exit 2); in auto mode the result is judged per file and the JXL is kept with the reason. The general rule and the list of what is never deleted: [what is never deleted](guide_delete_safely.md#what-is-never-deleted).

What still deletes, behind its gates:

- **The bit-exact recovery of a JPEG archive**, only when the recovered JPEG matches the archive's `checksums.md5` line in that run. An archive without its line, or a run with `--no-verify`, is kept: djxl 0.11 and 0.12 can rebuild another JPEG with exit 0 from an archive cjxl 0.13 wrote with its defaults ([below](#an-archive-every-libjxl-rebuilds-bit-for-bit)), so only the comparison proves it.
- **A 16-bit PNG** deletes its JXL, except for these, which are always kept:
  - a JXL with floating-point or deeper-than-16-bit samples, or with an extra channel other than alpha: no 16-bit PNG copies it. It is judged from `jxlinfo` and from the file's header read in Python, and kept when neither can tell;
  - a JPEG archive: a pixel decode leaves out the original JPEG's bytes;
  - a master that carries TIFF tags (`jxlphoto-tifftag`: an IPTC block, Photoshop resources, a scanner's private tags), which a PNG cannot hold;
  - a page of a split multi-page TIFF (`jxlphoto-mpg`, or `jxlphoto-pages` above 1);
  - a master whose extra channel is a scanner's infrared (`jxlphoto-extrasamples:0`, which a PNG calls alpha);
  - a master whose PNG carries another profile than the master's own (a colour-converted copy).
- **An export the run did not write** (it skipped it) never deletes its master: an editor may have retouched it since. Only an export this run writes does.

The keep reasons of a JPEG source (an HDR gain map, a Motion Photo, data after the picture) read the file's content, not its name: a JPEG named `.png` is judged as a JPEG, and a source that cannot be read is kept ([a JPEG with an HDR gain map](behavior_and_limitations.md#a-jpeg-with-an-hdr-gain-map-converted-lossy-to-jxl)).

## A JXL made from a rotated JPEG

Such a JXL keeps the pixels as the JPEG stored them, plus the orientation in its codestream, and `djxl` turns them upright on every decode. `jxlinfo` tells which files these are; without it the scripts read the JXL's header themselves.

- **To JPEG** (`JPEG_ORIENTATION = "original"`, the default): the JPEG comes back as the camera wrote it, the stored pixel order and the original EXIF Orientation (6, 8, ...), also for a resized or sharpened derivative.
  - The turn back is an exact reordering of the decoded pixels, done by ImageMagick before the one JPEG encode, so it adds no loss; 4:4:4 chroma is kept at every quality, as djxl does.
  - `--jpeg-orientation upright` (or the setting) gives the turned pixels with Orientation 1. That is also what a PC without ImageMagick writes, with one warning per run.
  - An upright output drops the EXIF thumbnail, which shows the stored, lying order, and swaps ExifImageWidth and ExifImageHeight for a quarter turn.
- **To PNG**: always upright, Orientation 1; many viewers ignore a PNG's orientation.
- A copy the recompressor re-encoded has lost the codestream orientation; it carries `jxlphoto-orientation:<n>` and decodes the same way. The token is not left in the JPEG or PNG.
- XMP `tiff:Orientation`, the mirror some programs write, is removed wherever the EXIF Orientation is rewritten.

The bit-exact recovery returns the original JPEG, Orientation included. A master made from a TIFF is not affected: its pixels and its Orientation tag go through as they are.

**Metadata of a decoded file.**

- A decoded JPEG or PNG carries one EXIF block and one XMP block, both written from the JXL as it stores them: the EXIF block byte for byte (its only edits, the orientation, the EXIF thumbnail and the sizes, are made in the block, each value where it was), the XMP whole. What djxl itself wrote into the file (EXIF, XMP, the PNG's `Raw profile type` chunks) is removed first. A PNG exported from a JXL that was made from a PNG gets that PNG's `pHYs`, `tIME`, `sBIT`, `bKGD`, text and colour chunks back from the JXL's markers ([the markers](metadata_written.md#markers-in-xmp-dcrelation)).
- A JXL whose EXIF block is larger than a JPEG's EXIF segment holds (a PNG's or a TIFF's can be) gives a JPEG whose EXIF is copied tag by tag (log line `EXIF copied tag by tag`); an XMP over 64 KB goes into a JPEG field by field, as Extended XMP (`XMP copied by name`).

## What this script proves before it deletes

A source whose output already exists is reported as SKIP, and a skip normally blocks the delete. `--delete-skipped` finishes an archive interrupted between the conversion and the unlink ([finishing an interrupted archive](guide_delete_safely.md#finishing-an-interrupted-archive)). It never acts on the timestamp: the output must exist and pass the integrity check. What a fresh output proves before its source goes is in [what each conversion proves](guide_delete_safely.md#what-each-conversion-proves-before-it-deletes); what stands behind the delete of a source whose output already existed depends on the direction:

| Direction | Flags | What backs the delete of a skipped source |
|---|---|---|
| JPEG to JXL, lossless | `--force-transcode` | **Provenance proven.** `checksums.md5` holds the source's MD5 under the output's name; the source is hashed again and must match, so a different file with the same name is rejected. A JXL without its line (a run stopped midway, or `--no-md5`) is accepted only when `djxl --reconstruct_jpeg` gives this JPEG back byte for byte; the line is written then |
| JXL to JPEG, lossless | `--force-transcode --decode` | **Provenance proven, bound to the JXL's content.** The stored hash is the original JPEG's, and the recovered JPEG on disk must match it. The JXL itself must be the file that was archived: its own MD5 is stored beside it (a `<name>.jxl-md5` line); older databases fall back to `djxl --reconstruct_jpeg` (djxl 0.12 or later). A same-named JXL that was never archived fails both, and when no proof can run the source is kept |
| JXL to JPEG or PNG, lossy | `--force-convert --decode` | Nothing: an export that was already there never deletes its JXL, since it may have been retouched since (only an export this run writes can, and only a 16-bit PNG) |
| JPEG or PNG to JXL, lossy | `--force-convert` | The output's provenance marker names this source and its current bytes, plus a structural check, and the JXL is decoded and compared with the source (below). A JPEG with an HDR gain map (Ultra HDR, ISO 21496-1, Apple), a Motion Photo, other data after the picture than a camera's previews, or a header segment the JXL does not carry, and a PNG with a chunk the JXL does not carry, are always kept: the lossy JXL holds the standard picture and its metadata only |

### The lossy directions prove the file and the picture

Before a pixel encode (`--force-convert`, except a JPEG at `--distance 0`) the source must be whole: a PNG's every chunk CRC-checked and its image data inflated to exactly the size its header asks for; a JPEG's main image ending in its end marker, read by cjxl's strict JPEG parser (without reconstruction data: a Motion Photo's video after the picture is not judged) and, when ImageMagick is on the PATH, by libjpeg ("Corrupt JPEG data" is damage; "Invalid SOS parameters for sequential JPEG" is not); a CMYK, 12-bit, arithmetic-coded or 4:1:1 JPEG by ImageMagick only (without it such a JPEG is an error: it cannot be checked). A JPEG cjxl's strict reader refuses is an error that says "the image cannot be proven whole": damaged, or a sound one cjxl cannot rebuild (a progressive JPEG with a restart marker every row) ([limits](behavior_and_limitations.md#a-damaged-jpeg-or-png-is-an-error-never-converted-or-deleted)). A damage warning cjxl prints while it encodes (libpng's `ADLER32`, libjpeg's `Premature end of JPEG`) is damage too. Damage is an `ERROR` for that file: nothing is written and the source stays.

Before the source goes, the JXL is decoded (djxl) and compared with the source decoded by imagecodecs, turned upright by its EXIF orientation: every frame of an animation; a lossless JXL must be pixel-identical (for a PNG whose `sBIT` says it holds fewer bits, at that precision; a 16-bit PNG whose `sBIT` says 8 is refused in a lossless conversion when its pixels hold more: cjxl would keep 8 bits); a lossy one must be the same picture (`VERIFY_LOSSY_MIN_MEAN_RATIO`, the encoder's floor, and `VERIFY_LOSSY_MIN_PSNR`, 25 dB, or 18 dB above distance 1; up to distance 0.25 also the worst part of 64 x 64 pixels, 23 dB up to 0.1 and 21 dB up to 0.25; colour under a fully transparent pixel is not compared). A JXL that keeps its source's profile as a lossy ICC blob (djxl decodes it as linear sRGB) is compared after its decode is converted to that profile with littleCMS; a conversion that fails keeps the source. It cannot be compared without numpy and imagecodecs, or for a CMYK JPEG: the source is kept, with the reason. A source that holds something the JXL does not carry (a JPEG's comment, a phone's own APP segment, Photoshop resources other than IPTC; a PNG's private chunk, or more than 4 KB of `pHYs`, `tIME` and text chunks) is named per file and kept too ([what is left out](behavior_and_limitations.md#what-a-lossy-jpeg-or-png--jxl-leaves-out)). A 16-bit PNG export is checked the same way before its JXL goes: whole, its image data the one the run recorded when it wrote it, its pixels identical to the JXL's.

Nothing is stored for a lossy conversion, and its output cannot reproduce its source. What ties the existing output to the source you are about to delete is the `jxlphoto-src` / `jxlphoto-srcsum` marker every lossy output carries:

- it must name this source (`--provenance content` also accepts the same source bytes), so an unrelated file with the same name, the camera's own JPEG next to an archived master, keeps the source;
- the source's bytes must still match the `jxlphoto-srcsum` the output recorded: a source replaced since the conversion keeps itself (re-convert it with `--overwrite`);
- outputs written before the markers, or by another tool, keep their source.

The exception is `--force-convert --distance 0` on a JPEG. It makes a `jbrd` container, which never carries markers, and records the MD5 and the JXL's self-hash in `checksums.md5` like a lossless transcode, so a later run can prove the pairing. Use `--delete-skipped` on a lossy direction only when you know the archive's provenance yourself: the run prints that warning at startup, and the wizard asks a separate confirmation (default No) before arming it.

### Without a stored checksum

The lossless directions refuse by default (`DELETE_SOURCE_REQUIRE_MD5 = True`), except a JPEG to JXL archive that `djxl --reconstruct_jpeg` proves. `False` allows that delete and logs the missing provenance per file; a recovery from JXL to JPEG still needs the line.

### Bit-exact recovery is proven, not assumed

- The delete gate of the encode direction runs a real `djxl --reconstruct_jpeg` against the source before the JPEG is unlinked. A JXL can carry a `jbrd` box and pass every structural check and still fail to rebuild (see `--repair-jbrd`).
- If the reconstruction does not reproduce the source bytes, the JPEG is kept. With djxl older than 0.12, which has no `--reconstruct_jpeg`, the source is always kept on the encode direction.
- The decode direction deletes a JXL only when the rebuilt JPEG matched its `checksums.md5` line in the same run; djxl's exit code 0 is no proof.

### Other reasons a source is kept

- A lossy conversion whose metadata copy or marker write fails is an error for that file: the output is removed and the source kept. A source with nothing to copy ("No writable tags") is not a failure.
- A lossy output that leaves metadata out which the script does not declare: `KEEP (its output leaves metadata out: ...)`, with a `>Metadata left out | ...` WARNING. The end of the run counts them.
- A JXL with a `jxlphoto-codesum` that does not match its picture data is not exported (an error). A jbrd archive carries no record and is not affected.
- A source changed on disk since this run read it is kept; the next run judges it.
- A run interrupted with Ctrl+C deletes nothing after the press.

## Repairing broken JPEG reconstruction (`--repair-jbrd`)

v2.0.0 to v2.0.3 wrote XMP provenance markers (`jxlphoto-src:`, `jxlphoto-srcsum:`) into every JXL, including `jbrd` containers. For a source JPEG that already had XMP (typical of Lightroom and Capture One exports) that appended XMP makes `djxl --reconstruct_jpeg` fail: the original JPEG stops being recoverable bit for bit while every other check still passes. JPEGs without XMP were unaffected. Current versions never write markers into a `jbrd` container (their provenance is `checksums.md5`). For archives written by the affected versions:

```powershell
# Audit only: reports OK / WOULD REPAIR / STILL BROKEN per file
py jxl_jpeg_transcoder.py "D:\Photos\2024" --repair-jbrd --dry-run

# Fix: strips the markers from the files that fail and retests each one
py jxl_jpeg_transcoder.py "D:\Photos\2024" --repair-jbrd
```

- Files whose reconstruction already works are left untouched.
- The repair runs on a copy next to the file: the markers are removed there and the reconstruction is retested, and only a copy that reconstructs replaces the original. The image data, the `jbrd` box and the EXIF of the copy must be the same bytes. A file that cannot be repaired stays byte for byte as it was and is reported `STILL BROKEN` with the reason (a read-only file, or one open in another program, too). `--dry-run` runs the same test on the copy and throws it away, so `WOULD REPAIR` is a tested prediction.
- A repaired file reconstructs again; the recovered JPEG may differ in metadata bytes (the XMP was rewritten, by another version of ExifTool than the one that wrote it) while the image data is identical, so its MD5 can be another than the original JPEG's. The MD5 that the line named before is then kept in `checksums.md5` under the name `<name>.jxl.jpeg-before-md5` (all zeros when no line said which JPEG it was). If you still have the original JPEG, its MD5 no longer matches the database and an encode-direction `--delete-source` keeps it, correctly.
- `checksums.md5` is refreshed for every repaired file that had an entry: the rebuilt JPEG's MD5 and the JXL's new self-hash are appended, before the file is replaced, and taken out again when Windows refuses to replace it. Two answers of djxl must agree on that MD5. When the file cannot be written (held by another program) the file is left as it was and reported `STILL BROKEN`; the next run repairs it. A file that rebuilds the JPEG its line names but whose self-hash line names other bytes gets that line filed again (`SELF-HASH LINE RE-FILED`). A repair done by v2.31.0 or older could leave the old line: [known issues](known_issues.md).
- An archive with its `checksums.md5` line is `OK` only when the JPEG rebuilt now is the one the line names. Otherwise it is `REBUILDS ANOTHER JPEG`: with djxl 0.11 or 0.12 the likely cause is an archive cjxl 0.13 wrote with its defaults (check it with djxl 0.13 or later); with djxl 0.13, a JXL that is not the file the line was written for, or a damaged one. Nothing is changed in such a file.
- A JPEG that does not come back is asked for a second time, from the disk, before anything is said or done. When djxl or ExifTool gives no answer (too little memory, a program that did not run or was ended), or djxl gives two different ones, or ExifTool cannot write its copy, the file is `NOT KNOWN`: nothing is written, and that says nothing against the file. Two different answers can be a sign of faulty memory in the computer. With a djxl before 0.13, a JPEG that does not come back is `NOT KNOWN` too, unless removing the markers mends it.
- A file that cannot be read (held by another program, gone meanwhile) is `COULD NOT BE READ`, never "without jbrd". The exit code is 1 while any file is still broken, not known, rebuilds another JPEG or could not be read, else 0.
- A leftover of an interrupted run (`<id>_<name>.tmp`) whose JXL is not there is named: it may be the photo itself, and no run removes it. Look at a copy of it with the ending `.jxl`.
- `--answer OUT` (only with `--repair-jbrd --dry-run`) writes one JSON line per file to OUT as the audit goes: path, size, date, state and reason. It is what *Care of the archive* in the [window](window.md#settings) reads. A file whose JPEG does not come back is asked a second time, from the disk, before that is written. A file that waits in the cloud (OneDrive and the like) is not opened, so nothing is downloaded: it is named as such and is in no other number.

Every JPEG to JXL archive made with v2.0.0 to v2.0.3 should pass through this check once before the source JPEGs are discarded ([upgrading](upgrading.md)).

### EXIF for IrfanView

The same run also rewrites the metadata layout of every `jbrd` JXL whose EXIF IrfanView cannot read: a compressed EXIF (`brob` box, what files written before v2.19.2 have), or an Exif box too far behind in the file. It logs `EXIF MADE READABLE (<reason>)`, or `WOULD MAKE EXIF READABLE` on a dry run.

- The JPEG is rebuilt and given to cjxl again with plain boxes; only its Exif and XMP boxes replace the compressed ones. The codestream and the `jbrd` box keep their bytes, checked byte for byte.
- The copy must rebuild the very same JPEG (MD5) before it replaces the file. Otherwise the file is left as it was and the run logs `EXIF LAYOUT LEFT AS IS (<reason>)`, a warning: the archive is fine and the exit code stays 0.
- The file keeps its modified date, and its new self-hash is appended to `checksums.md5` when it has lines there.
- A read-only file, one open in another program and one that may hold a signature (C2PA) are left as they are, with the reason.
- Where `checksums.md5` was made by `md5sum` (its line is the MD5 of the JXL itself), the MD5 of the JPEG that came back is added, or the archive would read as another JPEG's.
- With `COMPRESS_METADATA_BOXES = True` the layout is left alone: you chose the smaller file.
- It uses cjxl; without it on `PATH` the repair still runs and says, once, that the layout was not checked.

### Decode-side remedies

When a lossless JXL to JPEG decode hits the damage, the error names both remedies:

- `--repair-jbrd` heals the archive. Run it on a copy of the files first if you want to be safe; a file is replaced only when the repaired copy provably reconstructs.
- `--auto-repair-jbrd` is the "I just want my JPEGs" path: on a failed reconstruction it repairs a copy in the system temp, decodes from it and leaves the JXL untouched. The recovered JPEG has identical image data but re-serialized XMP, so it is not bit-identical to the original, and the delete gate never deletes that JXL in the same run.

In the wizard, the repair is the [maintenance menu](README_jxl_tools.md#maintenance-menus) "JPEG archives" (menu 7).

## Existing outputs and `--provenance`

Every `--sync` or `--overwrite` run, in any mode and with or without a delete, refuses to overwrite an output that is provably another source's. The overwrite is the loss when an earlier run already deleted that other source. The refusal is an error for that file (exit 1). What counts as "provably another source's":

- a provenance marker naming a different file (every lossy output carries one). `path` (the default) compares the recorded location, so a moved or renamed folder reads as a different source; `content` also accepts matching source bytes, at the price of reading and hashing every source;
- a lossless JPEG archive (`jbrd`) whose recorded `checksums.md5` line is not this JPEG's: another photo, or this one edited since. Rename the edited JPEG, or move the old `.jxl` to another folder first. Do not delete it while its own JPEG is gone;
- on the JXL to JPEG recovery, an existing JPEG that is not the one this JXL recorded;
- a lossless archive with no recorded checksum is its own record: `djxl --reconstruct_jpeg` must give that JPEG back, or it is refused, also when the reconstruction cannot run or fails. A dry run does not reconstruct and says how many a real run will check;
- on the lossy decode, a JPEG or PNG with no `jxlphoto-src` marker at the output (the camera's own JPEG next to the master, say), unless `--overwrite` is typed.

The order matters for an existing `.jxl`: its `jbrd` box is asked first, so an archive is judged by its checksum line and never by a marker its JPEG's XMP may carry, and a box that cannot be read is refused. On top of that:

- the lossless transcode never writes over a `.jxl` without a `jbrd` box (another program's JXL, a derivative, an older master);
- a JPEG or PNG to JXL re-encode (`--force-convert`, auto mode's PNGs) replaces a `.jxl` without the toolkit's marker only with `--overwrite` typed (`--sync` alone refuses it), and never, even with `--overwrite` or `--no-overwrite-guard`, when the source is an export made from a JXL: a plain one never replaces the JXL it names nor one that names no source, a resized, sharpened or colour-converted one never replaces a master ([why, and what to do](behavior_and_limitations.md#a-copy-made-from-a-jxl-never-replaces-it)). An export archived in a folder of its own and made again with the same recipe replaces its own JXL;
- both routes to a JXL: a JPEG or PNG saved again while it is being encoded is an error of that file, with no JXL and no checksum line; the next run archives the new version;
- in auto mode the JXLs a deleting run leaves untouched still count for the "output would overwrite another input" abort (exit 2).

With `--delete-source` in modes 2, 4, 5, 6 and 7 (they drop the folder structure, so two sources with the same name in different folders land on the same output) every existing output must prove it came from this source before it is overwritten and its source deleted. Without `--delete-source`, `--sync` or `--overwrite`, `--provenance` has nothing to check and the script says so. The lossless JXL to JPEG path uses `checksums.md5` instead of a marker, because its output must stay byte for byte the original and cannot carry one. `--no-overwrite-guard` turns off only the "marker names another source" refusal ([why and when](behavior_and_limitations.md#renamed-folders-and-the-overwrite-guard)).

## Smart Sync Mode (`--sync`)

`--sync` redoes an output only when its source is newer than it (by modification time). No output: process normally. Output exists and the source is newer: overwrite. Output exists and the source is older or the same age: skip. It resumes interrupted batches, refreshes an archive when sources change and serves incremental backups.

| Flag | Behaviour |
| --- | --- |
| (none) | Skip existing outputs (safest for a first run) |
| `--overwrite` | Overwrite existing outputs |
| `--sync` | Overwrite only if the source is newer; wins over `--overwrite` |

**A JPEG and its archive in one folder.** In auto mode, an in-place run (`--mode 8`) sees a JPEG and its own archive as each the other's output, so one of the two is always "newer".

- The pair is up to date when the archive (a lossless one, with its `jbrd` box, bound to its line by its own content) has a `checksums.md5` line that is that JPEG's MD5: neither file is written and the run goes on with the rest.
- Only a pair the run would otherwise write is checked, so a plain run reads none of those JPEGs.
- Without the line, or with another MD5 (a re-exported JPEG), the run stops with "Output would overwrite another input" (exit 2). So does `--overwrite`, which asks for every output again, including each of the two over the other.

### An export you edited is not written over

Every JPEG or PNG this script exports from a JXL (a faithful export or a derivative) records its image data in its XMP (`jxlphoto-pixsum:c1:<md5>`; see [metadata written](metadata_written.md)). An editor keeps that mark when you retouch the file, but the image data no longer matches it. A later `--sync` with a newer master, or a run whose derivative recipe changed, then refuses that file instead of writing over your edit.

- The refusal is an error for that file (exit 1) until you move or rename it; a dry run says `would REFUSE`.
- `--overwrite` replaces it anyway, as the decoder does for an edited TIFF, and says so: a WARNING for each (`replaced an edited export: ...`) and the list again at the end of the run. `--overwrite --dry-run` names each one (`DRY | would REPLACE an edited export | ...`).
- A dry run starts no ExifTool: an export whose XMP is in extended segments (a long Photoshop history) is listed as `not checked for an edit`; the real run checks it.

A damaged export, one that carries the record but fails the integrity check (cut by a crash, a full disk, a copy that stopped), is not called edited: it is refused as `is DAMAGED`, the same way (delete it, or pass `--overwrite`, which replaces it with a WARNING of its own). An export whose record cannot be read or compared is refused too, and `--overwrite` replaces it with `replaced an export whose pixel record could not be checked`. A metadata-only edit (a caption, keywords, a rating) is not an edit. Exports made by v2.31.0 or older carry no record and are judged as before.

## ICC Color Management

### Preserving the original ICC (default)

`py jxl_jpeg_transcoder.py photo.jxl --force-convert` gives an output in the master's own colour space (ProPhoto, AdobeRGB, ...).

- When a lossy master keeps its real profile only in XMP (the `jxlphoto-iccprofile` copy; the encoder's cautious ICC test does this for scanner and table-curve profiles), that profile becomes the JPEG or PNG's ICC and the pixels stay as djxl decoded them.
- A lossy master that stores its whole profile as an ICC blob is decoded by djxl in linear sRGB; the script converts it back to its own profile through ImageMagick, which is then required.

### Converting

- `--to-srgb` (or `--icc-profile sRGB`) and `--icc-profile AdobeRGB` convert from the source's own profile with a real profile (LittleCMS through Pillow), relative colorimetric. ImageMagick's mathematical `-colorspace sRGB` is only the fallback when Pillow is missing. A file path works for any RGB profile.
- 8-bit exports are converted from 16 bits: the master is decoded at 16 bits, converted, and rounded to 8 bits at the end. JPEGs and 8-bit PNGs made by v2.31.0 or older from an 8-bit decode in the master's own space could have colours off by up to 23 levels ([known issues](known_issues.md)).
- Which profile to choose: [colour conversion](guide_copies.md#colour-conversion).

| Scenario | Command | ICC handling |
| --- | --- | --- |
| Archival recovery | `--force-transcode` (JXL with `jbrd`) | The original JPEG, unchanged |
| Web delivery | `--force-convert --to-srgb` | Convert to sRGB |
| Print workflow | `--icc-profile AdobeRGB` or a lab's `.icc` | Convert to the target profile |
| Generic delivery | no ICC flag | Preserve the original |

## Resized and sharpened derivatives (`--resize-long/-short/-percent`, `--sharpen`)

The rules every derivative shares (what a derivative is, the no-upscale rule, the sharpening presets, resizing in the image's gamma space) are in [the recompressor's page](README_jxl_recompressor.md#derivatives-colour-conversion-resize-and-sharpening). This is what is particular to a JPEG or PNG made from a JXL:

```powershell
# A 2048 px JPEG from the master, with screen sharpening
py jxl_jpeg_transcoder.py "D:\Masters\IMG_0001.jxl" --force-convert --to-srgb --resize-long 2048 --sharpen screen --quality 92
```

- **The recipe is written into the file**: `jxlphoto-derived:sRGB@long2048+screen/q92` for the command above (colour, size, sharpening and, for a JPEG, its quality). A sync run redoes the file when the recipe asked for differs, so a new size, sharpening or quality needs no `--overwrite`.
  - A PNG's recipe records its depth (`/b8`, `/b16`) and an upright JPEG's records `/upright`. Each part is compared only when both recipes carry it: a typed `--bit-depth` over a PNG of another depth redoes it, and an older recipe never does.
  - A JPEG written by v2.24 or older has no quality in its recipe and is kept when the quality changes.
  - A grey master is never colour-converted: its recipe says `grey` instead of the target.
  - A derivative of an animated JXL is refused (it would keep one frame).
- **It is made of the photo, never of a thumbnail page.** The thumbnail page of a split TIFF (`<name>_page1_thumbnail.jxl`, marked `jxlphoto-thumb`) and a camera's unflagged 160 px thumbnail page (archived as `<name>_page1.jxl`) are skipped, also with `--icc-profile` or `--to-srgb` alone. A plain decode still converts every file, and a dry run still lists them (it reads no marker). A scanner's infrared channel and its mask page are left out of every derivative.
- **It never deletes its source and never replaces it.** `--delete-source` and `--delete-skipped` are refused (exit 2). The bit-exact recovery (`--force-transcode`, or `--decode` in auto mode) cannot shape pixels; combining it with the shaping flags is refused (exit 2).
- **It never proves the master is archived.** The `jxlphoto-src` and `jxlphoto-srcsum` markers are removed from the copied metadata and replaced by `jxlphoto-derived:<recipe>`: a 2048 px JPEG can never make a later `--delete-source --delete-skipped` run unlink the JXL master.
- **It refuses to overwrite what is not its own derivative**, even with `--overwrite`: an existing file without a `jxlphoto-derived:` marker may be a JPEG you exported yourself, so it is left alone and reported `REFUSED`. On a JPEG or PNG to JXL run, which ignores the shaping flags (said once), an existing JXL is judged without them. A colour-only run leaves to the skip logic an existing output with no derived label whose marks name this source: it may be an older colour export, a faithful export or your retouch of it.
- **Dimensions** in the EXIF and XMP are corrected to the output's own size after a resize.
- **Subsampling.** A JPEG made through ImageMagick (a colour conversion, a resize or sharpening) uses 4:2:0 chroma subsampling below quality 90 and 4:4:4 from 90 up; a JPEG written directly by djxl is 4:4:4 at any quality. A JPEG that takes the ImageMagick route only to be turned back to its original rotation keeps 4:4:4.
- **Size.** The JPEG's size is controlled by `--quality` alone. ImageMagick's q92 is not Capture One's: at the same file size ImageMagick needs about q82 to 83, and at the same q its file is about 50 % larger (and better).

## MD5 Verification (transcode only)

For lossless transcoding (JPEG, JXL, JPEG) the script keeps a `checksums.md5` database in each output folder, two lines per archive:

```
53b75f86f7c1042a38776eda47654fce  IMG_4550.jxl
7f3a91c2e58b40d6a12c9f04b6e28d51  IMG_4550.jxl.jxl-md5
```

The first line is the source JPEG's MD5 under the output's name; the second is the JXL's own MD5 under `<name>.jxl-md5`. Plain-name lookups match names exactly, so the companion line never shadows the first.

**When the lines are written.** As each JXL lands in its folder: with staging, when its folder leaves staging; without, right after the JXL replaces its temp file, never before. A run stopped in between leaves a JXL without its line. The next run that needs it (a deleting run) accepts that JXL only when `djxl --reconstruct_jpeg` gives the JPEG back byte for byte, writes the line and logs `ADOPTED`. A dry run does not reconstruct and says so.

**On decode** the recovered JPEG's MD5 is compared with the stored one. In a deleting run the gates also prove the JXL on disk is the file that was archived, not a same-named replacement:

- the self-hash line is compared directly;
- an older database, or a self-hash line that names other bytes (the JXL was rewritten after its line was filed), falls back to `djxl --reconstruct_jpeg` into a temp file (djxl 0.12 or later); `--repair-jbrd` files such a line again;
- a mismatch, or the proof being unavailable, fails closed: the source JXL is kept.

```
12:23:01 | INFO | [42/90] OK [MD5 PASS] | DSC_0042.jxl
12:23:01 | ERROR | [43/90] MD5 FAIL (output deleted) | DSC_0043.jxl
12:23:01 | WARNING | [44/90] OK (no MD5 stored) | DSC_0044.jxl
```

**A `checksums.md5` made by another program** (`md5sum *` in the folder) names every file by its own bytes, so the line for `photo.jxl` is the MD5 of the `.jxl` itself, never of a JPEG. When a line fails its comparison and is the `.jxl`'s own MD5, it is read as no line, with a WARNING per file:

- the recovery is `OK (no MD5 stored)`, and `--delete-source` keeps the archive (nothing proves the JPEG is the original);
- a skipped encode goes through the adoption by reconstruction (`ADOPTED`, which appends the toolkit's lines to that file);
- `--repair-jbrd` judges the archive as one without a line.

**Limits.** MD5 verification applies to lossless transcoding only: a lossy conversion changes pixel data on purpose. On decode, djxl runs with `--reconstruct_jpeg` from libjxl 0.12, which fails cleanly (a per-file error, the batch goes on) when the original cannot be rebuilt; an older djxl lacks the flag, and the recovery still runs with 0.11.2, the oldest accepted. djxl's exit 0 does not prove the rebuilt JPEG is the original: only the MD5 comparison does, which is why `--delete-source` deletes an archive only after `OK [MD5 PASS]` in the same run.

## Technical Details

### jbrd detection

The script reads the box chain of the JXL's container to the end of the file, so the `jbrd` box (JPEG bitstream reconstruction data) is found wherever it is. A bare codestream, or a file that is not a container, has none. A file that cannot be opened is "cannot tell", never "no `jbrd`". A match is exact (box type), so a false positive is impossible.

### An archive every libjxl rebuilds bit for bit

libjxl 0.13 marks the archive of a 4:4:4 or gray JPEG for LF smoothing by default: a viewer smooths the 8x8 block averages a little (at most 2 levels of 255, measured) when it shows the JXL. djxl 0.12 and 0.11 apply that smoothing when they rebuild the JPEG too (libjxl issue 4931, fixed in 0.13) and write a different file: pixels 1 to 3 levels off in a few percent of the samples, other bytes (15 of 76 JPEG fixtures). Nothing is missing from the archive; an older reader reads the new mark wrong.

- The script passes `--jpeg_reconstruction_lfs=0` to cjxl 0.13 and newer (the flag does not exist before) on both paths that write a `jbrd` archive: the lossless transcode and `--force-convert` at `--distance 0` on a JPEG.
- Measured on the 76 fixtures: same size; rebuilt bit for bit by djxl 0.11.2, 0.12.0 and 0.13.0.
- Archives made by cjxl 0.12 or older were never marked and need nothing. Archives written with cjxl 0.13 by v2.30.1-rc1 or older can fail this way: [known issues](known_issues.md).

### Where the first master came from (`jxlphoto-origin`)

A pixel re-encode (`--force-convert`) of a JPEG or PNG whose metadata carries no origin records `jxlphoto-origin:jpeg`, `png8` or `png16` (`png` when the depth cannot be read) in `XMP-dc:Relation`. The lossless `jbrd` direction never writes it, because XMP in a `jbrd` container would break `--reconstruct_jpeg`. The JXL to JPEG or PNG direction copies the marker it finds, so a JPEG decoded from a master and later re-encoded keeps the master's origin. Every output carries exactly one `jxlphoto-src` / `jxlphoto-srcsum` pair, its own: the source's pair is removed in the same ExifTool write that adds this output's.

### What a lossy conversion writes into the file

- One `xmpMM:History` entry naming this toolkit's version, from the `--force-convert` encode and from the JXL to JPEG or PNG decode (`derived` when resized or sharpened). A lossy JPEG to JXL ends it with the encode record (`gen=1 | cjxl d=1.0 e=7`). The lossless `jbrd` directions write no XMP and gain none. Format: [processing history](metadata_written.md#processing-history-xmpmmhistory).
- The JPEG's IPTC fields that its XMP lacks (caption, keywords, author, title, copyright, place, credit and the like), copied into the JXL's XMP, because a JXL has no IPTC box. The XMP already there wins ([IPTC copied into the XMP](metadata_written.md#iptc-copied-into-the-xmp)). Lossy JXLs made by v2.31.0 or older lack them ([known issues](known_issues.md)). The whole IPTC record also rides in `jxlphoto-tifftag:33723`, which the decoder writes back as a TIFF's IPTC block.
- The source's EXIF block as stored (the JPEG's APP1, the PNG's `eXIf`), maker notes included, and its XMP as one block (a JPEG's Extended XMP put back together). A block ExifTool refuses is copied tag by tag once (`EXIF copied tag by tag`).
- The source's ICC profile as `jxlphoto-iccprofile` when cjxl did not keep it as a profile (a lossy encode describes sRGB, Display P3 or a grey gamma in its own terms): an export or a decoded TIFF gets the original profile back. Lossy JXLs written by v2.31.0 or older: [known issues](known_issues.md).

### IrfanView and the EXIF

IrfanView reads a JXL's EXIF only from a plain `Exif` box near the start of the file. This script writes plain boxes with the Exif first (`COMPRESS_METADATA_BOXES = False`); cjxl's own default would Brotli-compress them, and IrfanView would then show only the file name. The EXIF is in the file in every case, and the JPEG rebuilt from the JXL is byte-identical either way. Files written before v2.19.2 are put right by `--repair-jbrd`. The viewer table and the measured saving of compressing: [viewers](messages.md#viewers).

## Performance

- **Workers**: the number of CPU threads, at most 16 by default.
- **Staging**: set `TEMP2_DIR` to an SSD when the source is on a hard disk, to keep read and write I/O apart. A move to another drive is read back (`VERIFY_STAGING_COPY`, always when deleting).
- **Effort**: keep 7 for JPEG transcoding; higher efforts give marginal gains.
- **Memory**: a colour-converted or resized copy decodes in memory where it can, otherwise through a temporary PNG; a plain decode has djxl write the file itself.

More: [speed and checks](speed_and_checks.md), [performance](performance.md).

## Exit codes, logs and serve mode

### Exit codes

| Code | Meaning |
|---|---|
| `0` | Success: every file processed or legitimately skipped |
| `1` | One or more files failed, or a single input file of the wrong kind (`--decode` on a file that is not a `.jxl`) |
| `2` | Usage error or aborted run: an input path that does not exist, duplicate output destinations, a staging folder or `TEMP_DIR` inside the input, an out-of-range option |
| `3` | You declined the delete confirmation |
| `130` | Ctrl+C: no file starts after it, the files in progress finish, the summary prints; a second press stops at once |

The table for all scripts: [exit codes](automation.md#exit-codes). A run with errors names the failed files again at its end (`Errors (N):`, WARNING lines, the first ten); not with `--summary-json`, where the wizard prints its own list.

### Logs

`Logs\jxl_jpeg_transcoder\YYYYMMDD_HHMMSS_<pid>.log` next to the script, or under `JXLPHOTO_LOG_DIR`. The opening line names the operation and the active settings (`TRANSCODE lossless | Mode: 8 | Effort: 7 | Store MD5: True | delete_source=False | ...`). Then one line per file, with one of these labels:

- `OK`, `RECONVERT` (an existing output rewritten), `DERIVE (sRGB@long2048+screen)`;
- `SKIP (exists)`, `SKIP (up to date)` with `--sync`. Before these, one line for outputs that do not say that they are that file's: [whose file is that](behavior_and_limitations.md#whose-file-is-that-before-a-photo-is-skipped);
- `OK [MD5 PASS]`, `OK (no MD5 stored)`, `MD5 FAIL (output deleted)`;
- `KEEP (reason)` and `DELETED source` in a deleting run.

More: [logs](automation.md#logs).

### Serve mode

`--serve` is for a program that converts many files one call at a time: the process starts once with the options every file shares, reads one JSON job per line on stdin (`id`, `input`, `output`: absolute paths, the output folder existing) and answers one JSON line per job on stdout. The format and what a program can rely on: [serve mode](automation.md#serve-mode).

The transcoder never deletes and never asks in this mode. These make it exit 2 before the first job:

- `--delete-source`, `--delete-skipped`, `--delete-confirm-off`, `--clean-staging`, `--repair-jbrd`, `--auto-repair-jbrd`, `-h`, `--version`;
- `DELETE_SOURCE`, `DELETE_SKIPPED` or `AUTO_REPAIR_JBRD` set to True in the script;
- a temp folder with `%` in its path, as it stops a single run.

A job that raises an unexpected error is answered (exit 2) and the process ends, so nothing half done reaches the next job. `jxl_photo.py transcode --serve ...` works the same; the wizard itself never uses it.

---

Part of jxl-photo: [README](../README.md) · [MIT license](../LICENSE)

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

# jxl_tiff_decoder.py

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

*This page is about the menu and the scripts. Using the window? [Find by task](README.md#i-want-to) leads to its pages.*

Batch JPEG XL → TIFF converter. It decodes JXL files back to editable TIFFs (16-bit by default) and puts the metadata back: EXIF, XMP, IPTC and the ICC colour profile.

It reads any JXL, lossless or lossy, made by the encoder, by `cjxl`, by an export from Capture One or by any other libjxl-based program. **The original ICC profile comes back:** `jxl_tiff_encoder.py` keeps the exact profile of the TIFF (curves, copyright and all) in the JXL's XMP, and the decoder attaches it to the new TIFF. That matters most for lossy JXLs, which plain `djxl` decodes with a generic profile built from the primaries ([ICC profile](#icc-profile)).

How to use it, step by step: [Archive TIFFs as JXL and get them back](guide_archive_tiffs.md#get-the-tiff-back). This page is the reference: every setting, every option, every rule of the script.

**On this page:** [At a glance](#at-a-glance) · [Settings](#settings) · [Options](#options) · [Output modes](#output-modes) · [Decode modes](#decode-modes) · [Original TIFFs](#original-tiff-masters-are-never-overwritten) · [Colour profile](#icc-profile) · [JPEG preview](#jpeg-preview) · [Metadata](#metadata-what-comes-back) · [Private tags](#private-tiff-tags-and-the-iptc-block) · [Limits](#known-limits) · [Multi-page TIFFs](#multi-page-tiff-reconstruction) · [Exit codes and logs](#exit-codes-logs-and-serve-mode)

## At a glance

- **Reads:** one JXL, a folder of JXLs, or a tree of them (the output mode decides how far it looks).
- **Writes:** one TIFF per JXL, or one multi-page TIFF for the pages of a TIFF the encoder split ([Multi-Page TIFF Reconstruction](#multi-page-tiff-reconstruction)).
- **Never overwrites an original:** a TIFF this tool did not decode (your master) is refused, not replaced ([details](#original-tiff-masters-are-never-overwritten)).
- **Deletes the JXL only on request** (`--delete-source`), and only after the TIFF is written and read back in full, and the decode was a full one, not a reduced copy; the pixels are not compared, since the TIFF is that JXL's decode ([what is kept](#about---delete-source)).
- **Needs:** Python 3.9 or newer with `tifffile numpy pillow imagecodecs`, plus `djxl` and `exiftool` (12.71 or newer) on `PATH`. `magick` (ImageMagick) is needed only for a lossy JXL that stores its profile as a blob: without it such a file is refused and never decoded to wrong colours. Download, `PATH` and checks: [install.md](install.md).

```powershell
# One file, next to the JXL
py jxl_tiff_decoder.py "D:\Photos\photo.jxl"

# One file, into another folder
py jxl_tiff_decoder.py "D:\Photos\photo.jxl" "D:\Output"

# A folder (not its subfolders), in place
py jxl_tiff_decoder.py "D:\Photos"

# A whole tree, a TIFF next to every JXL
py jxl_tiff_decoder.py "D:\Photos\2025 京都 伏見稲荷 [final]" --mode 8

# An export tree: only what is inside the _EXPORT folders
py jxl_tiff_decoder.py "D:\Photos\2025" --mode 7

# Run it again later: only the JXLs newer than their TIFF
py jxl_tiff_decoder.py "D:\Photos\2025" --mode 7 --sync

# 8-bit TIFFs for delivery, LZW compression
py jxl_tiff_decoder.py "D:\Photos" --depth 8 --compression lzw
```

Add `--dry-run` to any command to see what it would write, refuse or keep. To check a decoded TIFF yourself: [check a round trip yourself](guide_archive_tiffs.md#check-a-round-trip-yourself).

## Settings

The settings at the top of the script, with their defaults. Three ways to change one (a flag for one run, the settings file, an edit of the script) and the meaning of the `Where` column are on [settings.md](settings.md#three-ways-to-change-a-setting); the same rows, next to those of the other scripts, are in [settings.md](settings.md). In the `Where` column, `overlay` = the settings file may change it; **safety** = never read from the settings file; `script` = only at the top of the script.

### Output files

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `DJXL_OUTPUT_DEPTH` | `--depth` | `16` | `8` forces every page to 8-bit (about half the size, for delivery); a page decoded at 8 bits from a deeper JXL is a reduced copy and never lets `--delete-source` remove its JXL. `16` leaves the depth of each page to `DEPTH_POLICY` | overlay |
| `TIFF_COMPRESSION` | `--compression` | `"zip"` | `"zip"` (smallest), `"lzw"` (widest compatibility) or `"uncompressed"` (fastest to write, largest). The flag also takes `none` | overlay |
| `ADD_JPEG_PREVIEW` | `--no-preview` | `True` | Add a small JPEG preview page to a single-page TIFF, for Explorer and viewers ([JPEG preview](#jpeg-preview)) | overlay |
| `JPEG_PREVIEW_SIZE` | — | `256` | Longest side of that preview, in pixels | overlay |
| `DEPTH_POLICY` | `--depth-policy` | `"preserve_original"` | The bit depth each page comes back at, unless `--depth 8` forces 8: its own recorded depth, always 16, or 16 except 8-bit thumbnails ([policy](#per-page-bit-depth-policy)) | overlay |

### Colour and metadata

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `CLEANUP_XMP_ICC_MARKER` | `--no-icc-cleanup` | `True` | Remove the JXL's copy of the ICC profile from the TIFF's XMP once the profile is attached as the TIFF's own. The flag keeps the copy | overlay |
| `USE_MATRIX_MODE` | `--matrix` | `False` | Decode with the Matrix mode (linear decode plus LittleCMS) | script |
| `FORCE_BASIC_MODE` | `--basic` | `False` | Decode with the Basic mode: the profile djxl writes, not the one in the XMP | script |
| `FORCE_NONE_MODE` | `--none` | `False` | Decode with the None mode: no colour profile, EXIF only, and one mark that the TIFF is a reduced copy | script |
| `EXIFTOOL_IGNORE_MINOR` | `--exiftool-ignore-minor` | `False` | Run ExifTool with `-m` so a JXL whose maker notes it cannot parse still decodes (SilverFast's note does not need it). Refused with a delete | script |

### Multi-page TIFFs and thumbnails

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `RECONSTRUCT_MULTIPAGE` | `--no-reconstruct-multipage` | `True` | Rejoin the pages of a split into one TIFF. The flag writes one TIFF per JXL | overlay |
| `THUMBNAIL_HANDLING` | `--thumbnail-handling` | `"include"` | Thumbnail JXLs of a split: `"include"` them in the TIFF or `"ignore"` them. `"generate"` is accepted but not implemented: it behaves as `"include"`, with a warning | overlay |
| `THUMBNAIL_SUFFIX` | `--thumbnail-suffix` | `"_thumbnail"` | File-name suffix that marks a thumbnail JXL, used only when a file has no marker. Must match the encoder's setting | overlay |
| `ALLOW_INCOMPLETE_GROUPS` | `--allow-incomplete-groups` | `False` | With a delete: delete the JXLs of a split even when pages of it are missing | **safety** |

### Where the TIFFs go

The folder and word settings below take effect only in the mode named in each row; the modes themselves are in [Output modes](#output-modes).

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `CONVERTED_TIFF_FOLDER` | — | `"converted_tiff"` | Mode 1: subfolder made inside each JXL folder | overlay |
| `TIFF_FOLDER_NAME` | — | `"TIFF_16bits"` | Modes 3 and 5: the folder made for the TIFFs | overlay |
| `JXL_SUFFIX_TO_REPLACE` | — | `"JXL"` | Mode 4: the word in a JXL folder's name that gets replaced | overlay |
| `TIFF_SUFFIX_REPLACE` | — | `"TIFF"` | Mode 4: the word that takes its place | overlay |
| `EXPORT_MARKER` | `--export-marker` | `"_EXPORT"` | Modes 6 and 7: the folder name that anchors them (a folder that starts or ends with it, any case) | overlay |
| `EXPORT_TIFF_FOLDER` | — | `"16B_TIFF"` | Modes 6 and 7: the output folder made under the marker folder | overlay |
| `EXPORT_JXL_SUBFOLDER` | `--export-subfolder` | `""` | Mode 7: only the JXLs in this subfolder of the marker folder; empty means all of them | overlay |
| `EXCLUDE_FOLDERS` | `--exclude-folders` | `()` | Folder names left out of the search, in every mode. The flag takes names separated by `;`. Up to 3.0.0-beta1 only the flag has an effect, not the setting | script |

### Existing outputs and deleting

These are never read from the settings file: you choose them for a run, with the flag, or by editing the script.

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `OVERWRITE` | `--overwrite`, `--sync` | `"smart"` | `False` skips an existing TIFF, `True` overwrites it, `"smart"` redoes it only when the JXL is newer (what `--sync` says). `--overwrite` sets `True` | **safety** |
| `OVERWRITE_GUARD` | `--no-overwrite-guard` | `True` | Refuse to overwrite a TIFF whose marker names other JXLs. Refused together with `--delete-source` | **safety** |
| `UNDATED_OTHER_SCENE` | `--undated-other-scene` | `"refuse"` | In a run that deletes: an existing output that is not proven to hold its source's photo, where no camera wrote the capture time of both (scans). `"refuse"` keeps both (exit 1), `"replace"` writes over the older one and names it in the log ([the rule](behavior_and_limitations.md#another-photo-of-the-same-name)) | **safety** |
| `PROVENANCE_CHECK` | `--provenance` | `"path"` | How an existing TIFF is matched to its JXLs: by recorded location (`"path"`) or also by content (`"content"`) | **safety** |
| `DELETE_SOURCE` | `--delete-source` | `False` | Delete each JXL after its TIFF is written and verified, in every mode; irreversible | **safety** |
| `DELETE_SKIPPED` | `--delete-skipped` | `False` | With a delete: also delete the JXLs whose TIFF already exists and proves itself | **safety** |
| `DELETE_CONFIRM` | `--delete-confirm-off` | `True` | Ask for the time as a code before deleting; the flag is for programs that already asked | **safety** |

### Speed, folders and timeouts

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `TEMP_DIR` | — | `None` | Folder for the small temporary files; `None` is the system's. No `%` in its path (the run stops before the first file) and not inside the input folder | overlay |
| `TEMP2_DIR` | `--staging` | `None` | Staging folder: TIFFs are written there and moved to their folder when it is done. Not inside the input folder (exit 2) | overlay |
| `VERIFY_STAGING_COPY` | — | `True` | A move out of staging to another drive is read back and compared with the staged file. `False` does that only in a run that deletes | overlay |
| `DJXL_TIMEOUT` | — | `900` | Seconds allowed for one `djxl` call; a timeout is that file's error | overlay |
| `EXIFTOOL_TIMEOUT` | — | `900` | Seconds allowed for one per-file ExifTool call (the codec's timeout unless changed) | overlay |
| `EXIFTOOL_BATCH_STALL` | — | `180` | Planning reads: stop a batch of ExifTool reads after this many seconds without output | overlay |
| `EXIFTOOL_BATCH_TIMEOUT` | — | `1800` | Planning reads: stop a batch after this many seconds in all | overlay |
| `EXIFTOOL_STAY_OPEN` | — | `True` | Windows: keep ExifTool open and send it each file's commands instead of starting it every time | overlay |
| `PIL_MAX_IMAGE_PIXELS` | — | `None` | Pillow's limit on image size in pixels; `None` removes it (panoramas pass) | script |

Which of these change speed, and what each check costs: [speed and checks](speed_and_checks.md).

## Options

```
py jxl_tiff_decoder.py <input> [output] [options]
```

`input` is a JXL file or a folder; `output` is the output folder, used by modes 0 and 2 and ignored by the others (mode 1 says so in the log). Options are spelled in full: an abbreviation is an error. A flag on the command line wins over the settings file and over the top of the script.

### What to decode and where it goes

| Option | Default | What it does |
|---|---|---|
| `--mode 0-8` | `0` | Where the TIFFs go ([Output modes](#output-modes)) |
| `--export-marker M` | `EXPORT_MARKER` | Folder name that anchors modes 6 and 7, matched on folder names that start or end with it |
| `--export-subfolder NAME` | `EXPORT_JXL_SUBFOLDER` | Mode 7: only the JXLs inside this subfolder of the marker folder |
| `--keep-folders` | off | Mode 2 with an output folder: each TIFF goes into the same subfolder there, not all into one folder. Refused in other modes, with a delete and with an output folder inside the input. [Keeping the subfolders](modes.md#keeping-the-subfolders-in-mode-2) |
| `--exclude-folders NAMES` | setting `EXCLUDE_FOLDERS` | Folder names (not paths) left out of the search, separated by `;`. An entry with `\` or `/` is rejected at the start. [Leaving folders out](modes.md#leaving-folders-out) |
| `--link leave LINK PLACE` | none | Modes 6 and 7: leave this link out, so that it no longer ends the run with exit code 1. May be given several times. [Links in the library](modes.md#modes-6-and-7) |
| `--links FILE` | none | The same for many links: a JSON file with the answers |
| `--workers N` | `min(CPU threads, 16)` | Parallel files. The decoder does not lower it when memory is short |
| `--dry-run` | off | Show what would be written, refused or kept; nothing is written and no confirmation is asked. A dry run that would refuse files still exits 0 |
| `--version` | — | Print the toolkit version and exit |

### Existing outputs

| Option | Default | What it does |
|---|---|---|
| `--sync` | smart sync | Redo only the JXLs newer than their TIFF, and never over a TIFF this tool did not decode. Wins over `--overwrite` when both are given |
| `--overwrite` | off | Always overwrite an existing TIFF, including an original master the default sync refuses. Not in a run that deletes ([original masters](#original-tiff-masters-are-never-overwritten)), and never an original the encoder copied beside its JXL (`jxlphoto_sent_originals.txt` names it: [the complete destination](guide_complete_destination.md)) |
| `--provenance path\|content` | `path` | How an existing TIFF is matched to the JXLs it would replace or vouch for, in every mode. `path` compares the recorded location (free; a moved folder reads as another source). `content` also accepts matching bytes, so it survives moved folders, and reads every source. A mismatch is never overwritten. This script has NO `adopt` (the encoder has one): a TIFF written with `--none`, or before these marks existed, carries no record that can be added afterwards; use a mode that keeps the folder structure (0, 1, 3 or 8) for those |
| `--no-overwrite-guard` | guard on | Overwrite a TIFF whose marker names other JXLs (a renamed or moved folder) instead of refusing, with a log line per file. For libraries whose JXLs are never deleted. Refused with `--delete-source` (exit 2). The original-master and edited-decode refusals stay. [Renamed folders and the overwrite guard](behavior_and_limitations.md#renamed-folders-and-the-overwrite-guard) |
| `--undated-other-scene {refuse,replace}` | `refuse` | Only with `--delete-source`, and only where no camera wrote the capture time of both the file and the existing output (scans): one that is not [proven to hold the same photo](behavior_and_limitations.md#what-proves-that-an-output-is-this-photos) is refused (both files stay, exit 1) or written over and named in the log. Two different capture times are never replaced so |

### Colour

| Option | Default | What it does |
|---|---|---|
| `--matrix` | off | Matrix mode: linear decode, then a LittleCMS transform to the profile in the XMP (or to `--target-icc`) ([Decode modes](#decode-modes)) |
| `--basic` | off | Basic mode: attach the profile djxl writes, ignore the XMP's |
| `--none` | off | None mode: no profile, EXIF only, and one mark that the TIFF is a reduced copy. Refused with `--delete-source` (exit 2) |
| `--target-icc PATH` | none | With `--matrix`: convert to this profile, a file path or `sRGB`. Without `--matrix` the run stops with exit 2 |
| `--no-icc-cleanup` | cleanup on | Keep the JXL's copy of the profile in the TIFF's XMP (`jxlphoto-iccprofile`; `ICC:<base64>` in `CreatorTool` for JXLs written by v2.18.1 or older) |

### The TIFF

| Option | Default | What it does |
|---|---|---|
| `--depth 8\|16` | `DJXL_OUTPUT_DEPTH` (16) | `8` forces 8-bit pages; `16` leaves each page's depth to `--depth-policy` |
| `--compression TYPE` | `TIFF_COMPRESSION` (`zip`) | `zip`, `lzw`, `uncompressed` (or `none`) |
| `--no-preview` | preview on | Leave the JPEG preview page out |
| `--depth-policy POLICY` | `DEPTH_POLICY` (`preserve_original`) | `preserve_original`, `force16` or `preserve_thumbnails`: the depth each page comes back at ([policy](#per-page-bit-depth-policy)) |
| `--thumbnail-handling H` | `THUMBNAIL_HANDLING` (`include`) | `include`, `ignore` or `generate` (same as `include`, with a warning) |
| `--thumbnail-suffix S` | `THUMBNAIL_SUFFIX` (`_thumbnail`) | Suffix of a thumbnail JXL, a fallback for files without a marker. A third-party `holiday_thumbnail.jxl` stays a photo. Must not be empty |
| `--no-reconstruct-multipage` | rejoin | Decode every JXL to its own TIFF. Only files carrying the encoder's split marker are ever merged; this turns even that off |
| `--exiftool-ignore-minor` | off | Run ExifTool with `-m`: a JXL whose maker notes it cannot parse (an old phone's JPEG, say) is decoded, and the block is carried over as it is, unchecked, perhaps unusable. SilverFast's note and a note that is plain text do not need it, whatever camera the file names. By default such a file is an error and its JXL stays; the end of the run lists them. Refused with `--delete-source` (exit 2) |

### Staging

| Option | Default | What it does |
|---|---|---|
| `--staging PATH` | `TEMP2_DIR` | Write the TIFFs here first and move each folder's output when it is complete. A folder inside the input folder, or a `TEMP_DIR` inside it, stops the run (exit 2): what a stopped run leaves there would be read as a source next time |
| `--clean-staging` | off | Before converting, delete leftovers of earlier runs in the staging folder: only files this tool wrote (a long hexadecimal name prefix), never subfolders, and nothing touched in the last hour. Sweeps nothing while another run uses the same folder. Never in a dry run |

### Deleting

| Option | Default | What it does |
|---|---|---|
| `--delete-source` | off | Delete each JXL after its TIFF is written and verified, in every mode. Irreversible ([what is kept](#about---delete-source)) |
| `--delete-skipped` | off | With `--delete-source`: also delete JXLs whose TIFF already exists, to finish a run that was cut between the write and the delete. Without `--delete-source` it does nothing (warning) |
| `--allow-incomplete-groups` | off | With `--delete-source`: delete the JXLs of a multi-page split even when pages are missing. The group is decoded and named in a warning either way. Without `--delete-source` it does nothing (warning) |
| `--delete-confirm-off` | ask | Skip the confirmation (for a program that already asked). [The confirmation](guide_delete_safely.md#the-confirmation) |

### For other programs

| Option | Default | What it does |
|---|---|---|
| `--summary-json` | off | One machine-readable line at the end of the run, `##JXLSUM## {...}`, besides the normal log. The wizard reads it for every manifest row. [Summary for programs](automation.md#summary-for-programs) |
| `--serve` | off | Serve mode: one JSON job per line on stdin, one answer per line on stdout. Never deletes ([Exit codes, logs and serve mode](#exit-codes-logs-and-serve-mode)) |

### About --delete-source

A TIFF replaces its JXL only when it is a full decode of it: the TIFF opens and every page reads in full, every page of a split is there, and nothing in the list below applies. The pixels are not compared with the JXL. The canonical list, with the check behind each line, is in [what is never deleted](guide_delete_safely.md#what-is-never-deleted). For this script:

- **Kept, not an error:** a reduced decode (`--depth 8` from a deeper page; `--matrix`, which can drop alpha and expands grey to RGB; `--basic` with a profile other than the one recorded in the XMP; a later page whose maker note could not come back); a JXL that is an animation, has floating-point or deeper-than-16-bit samples, or has extra channels other than one alpha; a lossless JPEG archive (a JXL made from a JPEG: only the transcoder's bit-exact recovery deletes it); a JXL that changed on disk since the run read it; a multi-page split with missing pages; the thumbnail JXLs of `--thumbnail-handling ignore`; a scanner profile stored as a lossy ICC blob ([below](#a-lossy-icc-blob-of-a-scanner-profile-is-decoded-but-never-deleted)).
- **Kept when it cannot tell:** if neither `jxlinfo` nor the script's own reading of the JXL header can say what the JXL holds, the JXL is kept. Without `jxlinfo` the header read in Python decides.
- **Refused with exit 2 before any file:** `--none`, `--no-overwrite-guard` and `--exiftool-ignore-minor` next to a delete.
- **A TIFF without a metadata copy** (`METADATA COPY FAILED`) counts as a file error, and its JXL stays.
- **A TIFF that leaves metadata out** keeps its JXL: the run logs `>Metadata left out | <file> | ...`, and the KEEP line reads `the TIFF leaves metadata out: ... so the JXL stays the archive`. The same check judges an existing TIFF under `--delete-skipped`; a mismatch keeps the JXL, it never raises. The end of the run counts them (`Metadata: N file(s) with something left out, M with an unexpected difference`; `--summary-json`: `metadata_left_out`, `metadata_unexpected`).
- **A JXL whose picture data does not match its `jxlphoto-codesum` record** is an error: nothing is decoded and nothing is deleted. A JXL with no record (written before 2.31.1, or by another program) is used as before; the run ends with `N file(s) carry no integrity record ...`.
- This script has no `--verify-roundtrip`: its output depends on too many choices (depth, depth policy, mode, preview page) to be re-derived and compared. The check before a delete is the TIFF's integrity plus the rules above.

The first run of a deleting command asks you to type the current time as `HHMM` (exit 3 if you decline). The token is only asked when the plan can actually delete something: a re-run over a folder that is already decoded deletes nothing and exits 0 without asking.

## Output modes

The same nine modes in every script: [the modes at a glance](modes.md#the-modes-at-a-glance), with the names of the folders each script uses in [folder names per script](modes.md#folder-names-per-script). What the decoder does:

| Mode | Finds the JXLs | The TIFF goes | Example |
|---|---|---|---|
| `0` | the folder only, no subfolders | next to the JXL; with an `output` folder, into it | `photo.tif` |
| `1` | the folder only | into `converted_tiff/` (`CONVERTED_TIFF_FOLDER`) inside the JXL's folder. An `output` argument is ignored, with a warning | `.../converted_tiff/photo.tif` |
| `2` | every subfolder | all into the `output` folder (the input folder when there is none), flat | `output/photo.tif` |
| `3` | every subfolder | into `TIFF_16bits/` (`TIFF_FOLDER_NAME`) inside each JXL's folder | `.../JXL/TIFF_16bits/photo.tif` |
| `4` | every subfolder | into a sibling of the JXL's folder whose name has the word `JXL` replaced by `TIFF` (`JXL_SUFFIX_TO_REPLACE`, `TIFF_SUFFIX_REPLACE`; case-insensitive, as a whole word) | `Export_JXL/` to `Export_TIFF/` |
| `5` | every subfolder | into a sibling folder `TIFF_16bits/` (`TIFF_FOLDER_NAME`) next to each JXL's folder | `.../TIFF_16bits/photo.tif` |
| `6` | every subfolder, **only inside a marker folder** (`EXPORT_MARKER`) | `<marker>/16B_TIFF/` (`EXPORT_TIFF_FOLDER`); the first folder below the marker is dropped, deeper ones are kept | `_EXPORT/16B_TIFF/photo.tif` |
| `7` | like 6, **only inside one subfolder** of the marker (`EXPORT_JXL_SUBFOLDER`; empty = all of them) | like 6; with a subfolder, that folder is dropped and deeper ones are kept | `_EXPORT/16B_TIFF/photo.tif` |
| `8` | every subfolder | a TIFF next to each JXL, in place | `.../photo.tif` |

Notes:

- **Mode 4:** a folder whose name has no `JXL` word gets `_TIFF` added (`holiday` becomes `holiday_TIFF`), with a warning. A JXL at the root of the input comes out in a sibling of the input folder, outside the tree, with a warning ("Output outside input tree"). **Mode 5** does the same for a JXL at the root.
- **Modes 6 and 7** need a folder as input: a file stops the run with exit 2. A JXL directly inside the marker folder goes straight into `16B_TIFF/`. Files outside the marker are not touched. Which marker counts, and the other tools' output folders and derivative JXLs that these modes leave out: [Modes 6 and 7](modes.md#modes-6-and-7).
- **Modes 2, 4, 5, 6 and 7 drop folder structure.** Two JXLs with the same name in different folders land on the same TIFF: the run stops before writing anything, with exit 2, and names them ([Two files on one output](modes.md#two-files-on-one-output)). Modes 0, 1, 3 and 8 keep a TIFF with its JXL's folder.
- **A single file as input** works in every mode except 6 and 7 ([A single file as input](modes.md#a-single-file-as-input)).
- `--exclude-folders` works in every mode, but the flat modes 0 and 1 and a single file have nothing below the root to exclude.

```powershell
# Everything under the root EXCEPT the _EXPORT trees, in place
py jxl_tiff_decoder.py "D:\Photos\2025" --mode 8 --exclude-folders _EXPORT
```

## Decode modes

The decoder picks one of four ways to decode, from what the JXL carries and from the flags.

| Decode mode | When | What it does | Best for |
|---|---|---|---|
| **Roundtrip** | the JXL has the original ICC in its XMP (the default for the encoder's files) | djxl's decode plus the original profile from the XMP | files from `jxl_tiff_encoder.py`: the TIFF has the original profile |
| **Basic** | no profile in the XMP (the default), or `--basic` | djxl's decode plus the profile djxl writes | any other JXL |
| **None** | `--none` | djxl's decode, no profile, EXIF only (and a mark that it is a reduced copy) | web JXLs and sRGB workflows |
| **Matrix** | `--matrix` | linear decode, LittleCMS transform to a target profile | colour-space conversion |

### Roundtrip

The JXL stores its colour as native primaries, which is efficient; the XMP holds the exact ICC profile of the original TIFF. The decoder attaches that profile to djxl's pixels: the TIFF carries the original profile, so colours display as they did in the original, whatever the gamut (Adobe RGB, ProPhoto, Rec.2020).

A lossy JXL whose profile has no native form (eciRGB v2, a scanner profile with table curves) stores the whole profile as a blob, and djxl then decodes to linear sRGB. The decoder detects that case from djxl's two profile outputs, decodes to float and converts to the original profile with ImageMagick (measured 51.9 dB, the figure of the native path). That needs `magick`: without it the file is an error and its JXL is kept. When djxl writes neither profile, the file is also an error rather than a guess (libjxl 0.11.2 or newer writes both). Files the encoder wrote with its default `cautious` strategy for such profiles do not need any of this ([design notes](design_notes.md#scanner-profiles-and-the-cautious-icc-test)).

### Basic

For a JXL with no profile in the XMP: the decoder attaches the profile djxl generates from the JXL's own colour description (better than no profile). Used for most JXLs from other sources. With `--basic` on an encoder's file, the profile recorded in the XMP is ignored, and if it differs from djxl's the TIFF is a reduced copy and its JXL is never deleted.

### None

`--none`: djxl's decode and the EXIF. No profile (a viewer assumes sRGB), no XMP of the photo, no provenance marker and no JPEG preview; the private TIFF tags and the IPTC block a master of the encoder carries come back. The TIFF carries one mark (`jxlphoto-reduced:none`): that it is a reduced copy, and of which JXL. The encoder never writes it over that JXL ([why](behavior_and_limitations.md#a-copy-made-from-a-jxl-never-replaces-it)). Use it for consumer JXLs that carry no profile. Because that mark is not a provenance marker, a later run with `--delete-source` refuses these TIFFs in the modes that drop folder structure, and this script cannot add the marker afterwards.

### Matrix

`--matrix` (or `USE_MATRIX_MODE`): djxl decodes into linear Rec.2020, and LittleCMS converts to the target profile: `--target-icc` when given, else the profile recorded in the XMP, else the pixels stay in linear Rec.2020 with djxl's profile. Meant for colour-space conversion and tests of colour pipelines. `--target-icc` takes a profile file or `sRGB`.

- It fails closed. The profile djxl writes must say that the linear space was really used; djxl does not name the space of its output rightly for a lossless master, and such a page is an error (`--matrix: djxl did not decode into the requested linear space`) instead of a TIFF about a stop too dark. A colour transform that fails is an error too.
- **Pillow's LittleCMS path works in 8 bits**, so 16-bit output in Matrix mode is made by scaling 8-bit data, and the log says so. Use Roundtrip for full 16-bit fidelity.
- It decodes through PPM and an RGB-only pipeline: **alpha is dropped and grey pages become 3-channel RGB**. Both are logged. Because it cannot prove alpha was not dropped, `--delete-source` with `--matrix` always keeps the JXLs.
- `--target-icc` without `--matrix` stops the run with exit 2 (`--target-icc applies only with --matrix`).

## Original TIFF masters are never overwritten

The encoder's default mode 0 leaves `photo.tif` and `photo.jxl` side by side, and the JXL is newer. A plain sync decode into the same folder would see "JXL newer than TIFF" and replace your original master with a decode of it, lossy if the archive was lossy.

So the decoder tells its own outputs apart. Every TIFF it writes carries `jxlphoto-src`/`jxlphoto-srcsum` provenance markers. In the default smart sync an existing TIFF **without** them is an original, and it is **refused**:

```
WARNING | [1/1] KEEP (refusing to overwrite photo.tif: this TIFF carries no jxlphoto-src marker ...) | photo.jxl
...
WARNING | Refused: 1 existing TIFF(s) are not decodes of these JXLs — ORIGINAL masters (no jxlphoto-src marker), the decode of a DIFFERENT same-named JXL, or a decode EDITED since — and were NOT overwritten
```

The marker must also name **these** JXLs. A TIFF decoded from a different `photo.jxl` (another folder in mode 2, say) is not "up to date" for this one and is never overwritten by it: when an earlier run deleted that other JXL, its TIFF is the only copy of the photo. In the sync's "up to date" direction that TIFF is refused as above; when the run would overwrite it (the JXL is newer, or `--overwrite`) the refusal is an **error** (exit 1) and `--dry-run` previews it. `--overwrite` does not override it: rename one of the files, decode into another folder, or, when the JXLs were moved, use `--provenance content`. Whether they were moved the log says: one TIFF of each folder is compared (`N JXL(s) have an up-to-date TIFF that records another folder: a renamed or moved folder ...`, [the counts](behavior_and_limitations.md#whose-file-is-that-before-a-photo-is-skipped)).

- A refused file is **not** a skip. Its JXL is not decoded and is never deleted, not even with `--delete-source --delete-skipped`: the TIFF on disk is not that JXL's decode, so it proves nothing about it.
- Refusals are listed at the end of the run and reported to the wrapper (`Refused (existing TIFF is an original master)`). The exit code is unchanged: refusing is the intended, safe outcome. The summary also counts the original masters (`Refused (2): original TIFFs without this tool's marker — kept as they are`).
- `--dry-run` previews them (`would REFUSE`) and still exits 0.
- To decode such a folder, write somewhere else (`--mode 1`, `--mode 3`, an output folder), or pass `--overwrite` (without `--sync`) if replacing those TIFFs is what you want. Never together with `--delete-source`: **a run that deletes refuses an original master even with `--overwrite`** (`KEEP (refusing to overwrite …)`), and its JXL stays.
- TIFFs written in None mode carry no provenance marker (only the mark that they are reduced copies), so re-decoding over them also needs `--overwrite`. So do TIFFs decoded by v1.9.0 or older.

### A decode you edited afterwards is not decoded over

Photoshop and most editors keep a file's XMP when they save it, so a decode you retouched still carries the marker that names its JXL. Each decode therefore also records its pixels (`jxlphoto-pixsum:<pages>:<md5>` in `dc:Relation`), and before overwriting one of its own TIFFs, or letting a skipped TIFF vouch for a `--delete-skipped` deletion, the decoder compares:

```
WARNING | [1/1] KEEP (refusing to overwrite photo.tif: this TIFF was EDITED after this tool decoded it (its pixels no longer match the decode). Re-run with --overwrite to replace it anyway) | photo.jxl
```

- It is a refusal, like an original master: the JXL is not decoded and not deleted.
- **`--overwrite` replaces the edited TIFF, and says so:** `replaced an edited TIFF: photo.tif` for each file and `Edited TIFFs replaced (N):` at the end of the run (warnings, never errors). If the record cannot be compared, the replacement is also said (`replaced a TIFF whose pixel record could not be checked`). This holds in a deleting run too, for a TIFF that carries its own marker.
- Only the pixels count. A metadata-only edit (keywords, a rating) is not an edit here; a re-decode replaces it.
- The comparison reads the whole TIFF, so it runs only where a TIFF is about to be overwritten or to vouch for a deletion, never on an ordinary "up to date" skip.
- **A TIFF decoded by v2.8.0 or older has no pixel record.** The sync treats it as before and `--overwrite` replaces it without a word, but it can no longer vouch for a `--delete-skipped` deletion: nothing proves it was not edited, so its JXLs are kept (`KEPT … carries no pixel record (decoded before v2.8.1)`). Decode it again with `--overwrite` to give it a record; a later `--delete-skipped` run then deletes the JXLs.

### A lossy ICC blob of a scanner profile is decoded, but never deleted

A lossy JXL that stores its profile as an ICC blob decodes as linear sRGB and is converted back into the original profile (float decode, ImageMagick). For an input profile with A2B tables and no B2A table (a film scanner's, say) that way back is not the inverse of the way in, so the TIFF is only an approximation (27 dB on a real scan). The TIFF is still written, with a warning, but `--delete-source` keeps the JXL: `KEPT ... store(s) a scanner profile (no B2A table) as a lossy ICC blob`. The encoder does not write such files by default: its `cautious` strategy encodes them tagged sRGB with the profile in the XMP.

The other tools' folders and the derivatives that modes 6 and 7 leave out are described in [Modes 6 and 7](modes.md#modes-6-and-7); the settings file and the order in which it is read in [Three ways to change a setting](settings.md#three-ways-to-change-a-setting).

## ICC profile

A lossy `cjxl` encode converts the TIFF's ICC profile to native primaries, so a plain `djxl` decode comes back with a generic profile: it displays correctly, but it has lost the original curves, the copyright and the calibration details. The encoder prevents that by carrying the exact original profile in the JXL's XMP (`jxlphoto-iccprofile` in `dc:Relation`, `EMBED_ICC_IN_JXL` on by default in the encoder), and Roundtrip mode attaches it again:

```
TIFF with ProPhoto ICC
     ↓ jxl_tiff_encoder.py
JXL: native primaries + XMP (dc:Relation "jxlphoto-iccprofile:...")
     ↓ jxl_tiff_decoder.py (Roundtrip)
TIFF: the original ProPhoto profile again
```

For most uses the generic profile is close enough; for calibrated workflows the original is the right one. Why it is stored this way: [design notes](design_notes.md#the-original-icc-travels-in-the-xmp); what the JXL holds, and the byte-level facts: [jxl_color_internals.md](jxl_color_internals.md).

## JPEG preview

With `ADD_JPEG_PREVIEW` on, a single-page TIFF gets a second page with a JPEG preview, in a structure Capture One uses:

```
Page 0: 7195x4802 @ 16-bit (the image, ZIP, with its ICC profile)
Page 1: 256x171 @ 8-bit sRGB (preview, JPEG, no ICC, thumbnail flag)
```

Explorer and image viewers show the small page without reading the full image. The preview is converted from the page's profile to sRGB (a grey page keeps its values) and has no profile of its own; the profile is on page 0 only. Its longest side is `JPEG_PREVIEW_SIZE` (256). It is not added to a multi-page TIFF or in None mode, and `--no-preview` leaves it out. A TIFF rebuilt with a thumbnail page of the original keeps that page instead ([below](#a-thumbnail-page-the-encoder-left-out)).

## Metadata: what comes back

Each page of the TIFF gets the metadata its own JXL holds; ExifTool then writes the XMP in one rewrite of the TIFF:

- **EXIF:** each page gets the EXIF block of its JXL as stored: every tag of its IFD0, ExifIFD, GPS and Interop directories with the type, count and bytes it has there, written into the page right after its pixels. Nothing is added (no resolution of the decoder's own, none of the tags ExifTool calls mandatory) and nothing is cleaned up: a `Software` or `ImageDescription` is the master's, whatever it says. A page without a resolution comes back without one, a `SampleFormat` of 4 (void) comes back, and the TIFF takes the master's byte order (II or MM). The layout tags of another kind of image a JPEG's EXIF may hold (`YCbCrSubSampling`, the old JPEG tables) are not written: the TIFF's layout is its own. SilverFast's maker note, or one that is plain text, holds no offset: it is written into its page as it is, whichever page that is, after ExifTool's last write of the TIFF, and read back. Any other maker note is copied by ExifTool on page 0, which moves it with the offsets inside it, or rebuilds it (most cameras' JPEGs): the decoder then checks that ExifTool reads the same values in the TIFF as in the JXL, apart from the offsets and a preview the camera kept outside the note; on a later page it goes in as stored with those offsets moved, or, when they cannot be proven to follow it, is left out with a warning (`Not carried into the TIFF`): the TIFF is then a reduced decode (`jxlphoto-reduced:exif`) and its JXL is never deleted, in that run or a later one. A later page whose ExifIFD or GPS directory was the first page's in the original (its JXL says `jxlphoto-exif:inherited`) gets none, as in the original. A JXL whose EXIF cannot be read as stored has it copied tag by tag by ExifTool instead (`EXIF copied tag by tag`). TIFFs decoded by earlier versions carry a few tags of the decoder's or ExifTool's own and miss a later page's own tags: [known issues](known_issues.md#find-the-files-a-version-wrote).
- **XMP:** the whole XMP packet of the JXL, as a block, so namespaces ExifTool can read but not write (a film scanner's settings) survive. The toolkit's own page, group and depth marks are not carried over; the decoder writes its own `jxlphoto-src`, `jxlphoto-srcsum`, `jxlphoto-pixsum` (and, for a reduced decode, `jxlphoto-reduced`) in their place. A `jxlphoto-origin` mark is kept, so a TIFF encoded again later inherits it. The ICC copy is removed unless `--no-icc-cleanup`. One `xmpMM:History` entry is appended, naming the toolkit version and the `image/jxl → image/tiff` conversion ([Processing history](metadata_written.md#processing-history-xmpmmhistory)).
- **IPTC and private TIFF tags** come back from the encoder's `jxlphoto-tifftag` marks ([below](#private-tiff-tags-and-the-iptc-block)).
- **A thumbnail page the decoder rebuilds** (one the encoder left out) has no JXL and gets no tag of its own, not even a resolution.
- **A JXL made from a rotated JPEG** carries its orientation in the codestream, so djxl already turns the pixels: the TIFF's EXIF `Orientation` is set to 1 and XMP `tiff:Orientation` is removed, and the TIFF is upright. A TIFF → JXL → TIFF chain keeps the TIFF's own `Orientation`.
- **None mode** writes the EXIF (the same block, page by page), the private tags and the IPTC block, and one XMP value, the mark that the TIFF is a reduced copy.

A failed copy is not silent. ExifTool's exit code is checked; a corrupt tag or a failed write is logged as `METADATA COPY FAILED` and counts as a file error. The new TIFF is discarded, never promoted to its final name, and with `--delete-source` the JXL stays: it may hold the only copy of that metadata. Maker notes that ExifTool cannot parse are such a failure on page 0, unless `--exiftool-ignore-minor` is given (SilverFast's and plain text ones never are); JPEG and PNG outputs of the same JXL need no such option.

What the toolkit writes into a file, in all: [metadata_written.md](metadata_written.md). What a JXL cannot hold: [behavior and limitations](behavior_and_limitations.md#what-a-jxl-cannot-hold).

## Private TIFF tags and the IPTC block

The encoder keeps a TIFF's private tags (SilverFast's `35243` and `35244`, a program's own) and its IPTC block (tag 33723) in `jxlphoto-tifftag` marks. The decoder writes them back, byte for byte for the byte types, and for numeric types (SHORT, LONG, RATIONAL, DOUBLE) with their values in the new TIFF's byte order. The IPTC block comes back on page 0 as an UNDEFINED tag, whatever the original's declared type, and of any size. The decoder does not turn XMP fields into IPTC, and a master written by v2.26.1 or older has no IPTC block to return. A malformed mark is skipped, never a failed decode; a LONG8 tag (a BigTIFF type) is left out of the classic TIFF the decoder writes, with a warning. A tag too large for a marker (over 4 KB) comes back from the JXL's tag box (a `uuid` box with a `jxlphoto-tagbox` mark), byte for byte. A tag box that does not match its mark, or a TIFF page that does not hold the box's tags as they are, is a reason to keep the JXL.

## Known limits

The rest is in [behavior and limitations](behavior_and_limitations.md#known-limits-by-design). For this script:

- **Animation:** a JXL animation decodes to its first frame (TIFF has no animation). `--delete-source` keeps such a JXL, and a JXL with floating-point or deeper-than-16-bit samples: [a float, deeper-than-16-bit or animated JXL is not deleted](behavior_and_limitations.md#a-float-deeper-than-16-bit-or-animated-jxl-is-not-deleted-by-a-decode).
- **Grey with alpha** may give an RGB TIFF with some djxl versions; `--depth 8` makes it smaller when alpha is not needed.
- **Matrix mode** is 8-bit internally and drops alpha ([Decode modes](#matrix)).
- **A lossless JPEG archive** (a JXL made from a JPEG) decodes to a TIFF of its pixels, but is never deleted by this script: [JPEG archives](guide_jpeg_archive.md).

## Multi-Page TIFF Reconstruction

`jxl_tiff_decoder.py` reconstructs multi-page TIFFs from pages that carry the encoder's group marker (`jxlphoto-mpg:` in `XMP-dc:Relation`). Grouping goes by marker, not by name: files such as `scan.jxl` and `scan_page2.jxl` are never merged unless this encoder split them. Groups are keyed by folder and group id, so two encodes of the same TIFF into different folders are never merged either.

The page index and the thumbnail role come from the `jxlphoto-page:<N>` and `jxlphoto-thumb` markers; the file-name suffix is only a fallback for older JXLs. A third-party `portrait_thumbnail.jxl` without markers is a normal photo. Under `--no-reconstruct-multipage` the suffix counts only for a file that also carries a `jxlphoto-page` or `jxlphoto-group` marker (a legacy split page): an ordinary encoder output whose name ends in `_thumbnail` decodes as a normal full-resolution photo.

- `--thumbnail-handling include` (default): thumbnail pages go into the reconstructed TIFF.
- `--thumbnail-handling ignore`: thumbnail JXLs are left out. Their pixels do not reach the TIFF, so with `--delete-source` those JXLs are **kept** and reported (deleting them would destroy data you never got back). On later runs they form a thumbnail-only group that is skipped with a warning.
- `--thumbnail-handling generate` is accepted but not implemented: it behaves as `include`, with a warning.
- `--no-reconstruct-multipage`: every JXL decodes to its own TIFF.

The decoder's own JPEG preview is skipped in a multi-page TIFF.

### Incomplete splits

A split that arrives with pages missing (a JXL lost or moved, or a run pointed at a folder holding only part of it) still decodes to a valid TIFF, just a shorter one. Nothing downstream can tell: it passes the integrity check, and there is no checksum for "how many pages there should be". Every page of a split records how many the split produced (`jxlphoto-pages:<N>` in `dc:Relation`), and a group whose members do not add up is reported and its sources are **kept**:

```
Multi-page group is INCOMPLETE (the split recorded 3 page(s), and 2 are here
(page 0, 1)) | scan.jxl | decoding the pages that ARE here ...
KEEP (incomplete multi-page group; deleting would lose the missing pages)
```

The TIFF is written either way: the refusal is about deleting, never about decoding.

- **A gap in the page numbers is not, by itself, incomplete.** `--thumbnail-mode exclude` of the encoder drops the thumbnail page and leaves the real pages on their original indices, so an ordinary film scan of `[real, thumb, real]` archives completely as pages `{0, 2}`. Only the recorded count decides.
- **Archives written by v1.9.0 or older carry no count.** "No count" means "cannot tell", not "incomplete", so they are not refused. A group of exactly one page that is not page 0 is still caught, since that needs no count.
- `--allow-incomplete-groups` deletes the remaining JXLs anyway, for when the missing page is really gone and you want the archive finished. The warning naming the missing pages is printed either way.

### Groups with more pages than the split recorded

The opposite problem: files that do not belong to the group are pulled into it. It happens after a second archive cycle. A film scan is `[real, thumbnail, IR]`; excluding the thumbnail archives it as pages `{0, 2}`; the reconstructed TIFF is `[real, IR]`, and encoding it again **in the same folder** writes pages `{0, 1}` and leaves `scan_page2.jxl` from the first round. The encoder's group id identifies the split, so a leftover can never join a different split, and the encoder names such leftovers at archive time (`look like pages of a PREVIOUS split`). Nothing is deleted for you.

The decoder refuses to merge an oversized group. It first tries to resolve it: every output records `jxlphoto-srcsum` (the id of the source bytes), which differs between two encodes, so when exactly one set of members adds up to the recorded count, that set is the split and the rest are decoded on their own:

```
Multi-page group has 3 member(s) but the split recorded 2 | group 4721b88f... |
scan_page2.jxl came from a different encode of the same source (leftovers of an
earlier split) and will be decoded on their own. Delete them once you have
checked them.
```

When nothing tells them apart (every member shares one `srcsum`, or an archive has none), it fails closed: each file is decoded on its own, no TIFF is written under the group's name, and the run reports an error (exit 1):

```
REFUSING to merge multi-page group ... | scan.jxl, scan_page1.jxl,
scan_page2.jxl | each one is decoded on its own instead, so no TIFF is written
with a page that may not belong to it.
```

Every JXL still decodes either way. This is also what repairs archives already written by an older encoder, where all the members share one group id.

### Per-Page ICC Preservation

Each reconstructed page gets its own ICC profile when the source page had one. Pages that inherited the profile from IFD0 (flagged `jxlphoto-icc:inherited` in `dc:Relation`) are rebuilt without an ICC tag, matching the original TIFF's structure while keeping the effective colour interpretation.

### Grayscale and SubfileType Preservation

Single-channel pages are restored as 2D grayscale TIFFs; grey pages that inherited the profile come back without an ICC tag. Non-zero `SubfileType` values of the original TIFF are restored **exactly**, including `SubfileType=4` (MASK): `tifffile` accepts only 0, 1 and 2 in its own parameter, so other values are written as the raw TIFF tag (254), and a film scanner's IR or transparency page keeps its role. A lossless round trip of an RGB+IR scan returns `SubfileType` 4 as 4.

A second or fourth **channel** (grey plus extra, RGB plus extra: VueScan's RGBI layout keeps the IR this way) keeps its role too. JPEG XL stores it as alpha, so the encoder records the page's `ExtraSamples` (`jxlphoto-extrasamples:0` for an unspecified channel such as IR, `1` for associated and `2` for unassociated alpha) and the decoder writes it back. A JXL without that mark (written by v2.8.0 or older, or by another program) comes back as unassociated alpha.

> **IR channel and Digital ICE:** if your scanner software uses the IR page as a hidden channel for dust and scratch removal, test with one file before a batch of important scans. Those programs often rely on vendor-specific tags and on the exact page order, beyond the standard `SubfileType`. The page, its role, its extra-sample type and the vendor XMP come back; whether the original scanner software still recognises the file is the one thing this tool cannot promise.

### Per-Page Bit Depth Policy

The encoder records the original `BitsPerSample` (8 or 16) of each page in `XMP-dc:Relation`. `--depth-policy` (`DEPTH_POLICY`) says what the decoder does with it:

- `preserve_original` (default): every page comes back at its original bit depth, so the TIFF that comes back is the TIFF that went in.
- `force16`: every page is 16-bit.
- `preserve_thumbnails`: real pages 16-bit; thumbnail pages 8-bit if the original thumbnail was 8-bit.

This applies to every TIFF, split or not: the encoder records the depth on every JXL it writes. A JXL without a `jxlphoto-depth` mark (written by v1.6.0 or older, or by another program) comes back at 16 bits. `--depth 8` overrides the policy for every page.

### A thumbnail page the encoder left out

The encoder leaves a Capture One export's preview page out of the JXL (`THUMBNAIL_DROP_SOFTWARE`, or `--thumbnail-mode exclude`) and records it on the main page's JXL (`jxlphoto-droppedpage`: place, size, depth, colour samples, SubfileType). The decoder rebuilds that page from the main image at its place: same size and role, at the depth the depth policy gives a thumbnail of that depth, with no profile of its own and its colours converted to sRGB from the main image's profile. It does so with and without `--no-preview`, because it is a page of the original, not the decoder's own preview. **The decoder's own JPEG preview is not added to such a TIFF** (it now has two pages, and the preview goes only into a single-page TIFF), so a Capture One master comes back with its 160 px page in place of the 256 px preview. That page is not identical to the original's preview, and nothing compares them.

A record the main image cannot serve (grey against colour, a page larger than the main image) is skipped with a warning; `--thumbnail-handling ignore` rebuilds none. A master written by v2.31.0 or older has no such record, and its TIFF comes back with one page less; the TIFFs that older decoders wrote from it are in [known issues](known_issues.md#find-the-files-a-version-wrote).

### Examples

```powershell
# Rejoin multi-page TIFFs, thumbnail pages included, each page at its own depth
py jxl_tiff_decoder.py "D:\jxl" "D:\tiff" --mode 2 --thumbnail-handling include

# Only the real pages, ignore *_thumbnail.jxl
py jxl_tiff_decoder.py "D:\jxl" "D:\tiff" --mode 2 --thumbnail-handling ignore

# Every JXL to its own TIFF, never merge pages
py jxl_tiff_decoder.py "D:\jxl" "D:\tiff" --mode 2 --no-reconstruct-multipage

# Real pages at 16-bit, 8-bit thumbnails kept at 8 bits
py jxl_tiff_decoder.py "D:\jxl" "D:\tiff" --mode 2 --depth-policy preserve_thumbnails

# Film scans: main page, preview and IR/mask pages
py jxl_tiff_decoder.py "D:\film_scans_jxl" "D:\film_scans_tiff" --mode 2 --thumbnail-handling include
```

## Exit codes, logs and serve mode

**Exit codes.** `0` all files decoded or legitimately skipped (a dry run is always 0); `1` one or more files failed; `2` usage error or aborted (a bad option, a duplicate output, a full disk); `3` you declined the delete confirmation; `130` Ctrl+C. After a first Ctrl+C no file starts, the files in progress finish, no JXL is deleted after it (a multi-page group whose deletes had begun is finished first), and the summary is printed; a second press stops at once. The full table for the four scripts: [Exit codes](automation.md#exit-codes). A run with errors names the failed files again at its end (`Errors (N):`, the first ten, as warnings).

**Logs.** One log per run, `Logs\jxl_tiff_decoder\YYYYMMDD_HHMMSS_<pid>.log` next to the script (`JXLPHOTO_LOG_DIR` moves it). It opens with the toolkit version, the name of the log and one line with the mode, depth, compression and workers, then each file:

```
HH:MM:SS | INFO | jxl-photo <version> | jxl_tiff_decoder.py
HH:MM:SS | INFO | Mode: 0 | Depth: 16 | Compression: zip | Workers: 16
HH:MM:SS | INFO | [n/total] OK | photo.jxl (1 page(s))
HH:MM:SS | INFO | Done: 90 OK | 0 overwrites | 0 skipped | 0 errors
```

More about logs: [Logs](automation.md#logs).

**Serve mode (`--serve`).** For a program that decodes many files one call at a time: the script starts once, reads one JSON job per line (`id`, `input`, `output`, absolute paths) and answers one JSON line per job. It never deletes: `--delete-source`, `--delete-skipped`, `--delete-confirm-off`, `--clean-staging`, `-h`, `--version`, or `DELETE_SOURCE` or `DELETE_SKIPPED` set to `True` in the script, make it exit 2 before the first job, as does a temp folder with `%` in its path. `jxl_photo.py decode --serve ...` works the same. The protocol: [Serve mode](automation.md#serve-mode).

**Speed.** With `TEMP2_DIR` on a separate SSD, the TIFFs are written to fast storage and moved when each folder is done, which removes random-write contention on a hard-disk collection. A move to another drive is a copy, read back and compared with the staged file before it takes its name (`VERIFY_STAGING_COPY`); a file that appears at the output name during the move is never replaced. Decoding is usually faster than encoding. More: [speed and checks](speed_and_checks.md).

---

Part of [jxl-photo](https://github.com/rsilvabr/jxl-photo) · [README](../README.md) · MIT

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

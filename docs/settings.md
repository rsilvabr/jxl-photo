# Settings and options, with their defaults

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

*This page is about the menu and the scripts. Using the window? [Find by task](README.md#i-want-to) leads to its pages.*

Every setting at the top of the four scripts and every option of the scripts and the wizard, with its default and a line on what it does. Find the theme you need below; the long explanation of each is on the page the last column links to.

- **Scripts:** E encoder (`jxl_tiff_encoder.py`), D decoder (`jxl_tiff_decoder.py`), T transcoder (`jxl_jpeg_transcoder.py`), R recompressor (`jxl_recompressor.py`), W wizard (`jxl_photo.py`).
- **Default:** the value with no settings file and no flag, the same as in the script. A setting whose default differs between scripts has one row per default. A switch with no setting is `off` until you type it.
- **Where:** `overlay` (the settings file may change it), **safety** (never read from the settings file), `script` (only at the top of the script), `flag` (only an option). `speed` is added when it changes the time a run takes.
- **More:** where it is explained.

**On this page:** [How to change one](#three-ways-to-change-a-setting) · [Safety](#safety-settings) · [Quality](#quality-and-encoding) · [Where outputs go](#where-outputs-go) · [Re-runs](#re-runs-and-existing-outputs) · [Deleting](#deleting-and-verification) · [Colour](#colour) · [Pages, thumbnails, scans](#multi-page-tiffs-thumbnails-and-scans) · [Metadata](#metadata) · [Resize and sharpen](#resize-and-sharpening) · [Speed and memory](#speed-memory-and-disks) · [Running](#running) · [Maintenance](#maintenance) · [The menu's own](#the-wizards-own-settings)

## Three ways to change a setting

1. **A flag**, for one run. It wins over the other two. A job started from the wizard sends some options as flags (workers, export marker, the choices you made in its review), so those win over the settings file too.
2. **The settings file**, for every later run of a script, without editing any `.py` file. In the wizard: Settings (menu 9) → 2, pick a script, pick a setting, type the value; `-` puts it back to the script's own. Only rows marked `overlay` can be changed this way. [The menu](README_jxl_tools.md#settings-menu-9).
3. **The top of the script**: open the `.py` file and edit the variable. This is the only way for rows marked `script`, and the way for the safety settings that have no flag.

The settings file is a JSON file with one section per script:

```json
{"jxl_tiff_encoder": {"EXPLORER_THUMBNAIL_SIZE": 512}, "jxl_recompressor": {"CJXL_DISTANCE": 1.5}}
```

A script looks for it in this order and uses the first that applies:

1. the path in the `JXLPHOTO_SETTINGS` environment variable. Set but **empty** turns the file off (automation that must run with the script's own values does this). A path that does not exist changes nothing, and the log says so;
2. `.jxl_script_settings.json` next to the scripts, when it exists (a portable install);
3. `.jxl_script_settings.json` in your user folder (`%USERPROFILE%` on Windows).

Each script checks every value again when it starts (type, range, the allowed choices, folder names without a path separator) and ignores anything else, with a warning in the log. Every run's log has one line that names the file and what it changed, for example `Script settings overlay: C:\Users\me\.jxl_script_settings.json: 1 value(s): EXPLORER_THUMBNAIL_SIZE`.

Which copy of libjxl, ExifTool and ImageMagick the scripts run is no setting of a script: `jxl_photo.py setup` keeps it in a file of its own, `.jxl_photo_programs.json`, in the same places and order (`JXLPHOTO_PROGRAMS` names another file; empty turns it off). Unlike a settings file, one that cannot be read stops the run. [Which programs jxl-photo runs](install.md#which-programs-jxl-photo-runs).

## Safety settings

The settings marked **safety** are never read from the settings file. A file left in your user folder must not be able to switch off the protection of every later run, in every script, without anyone choosing that for the run. They are chosen per run, with the flag, or by a deliberate edit of the script. If the file names one anyway, the script ignores it and logs a warning. The same 24 names are protected in all four scripts (a name a script does not have does nothing there):

- **Deleting:** `DELETE_SOURCE`, `DELETE_SKIPPED`, `DELETE_CONFIRM`, `DELETE_SOURCE_REQUIRE_MD5`, `STORE_MD5`.
- **Guards on existing outputs:** `OVERWRITE`, `OVERWRITE_GUARD`, `NEW_EXPORT`, `UNDATED_OTHER_SCENE`, `PROVENANCE_CHECK`, `ADOPT_SCAN`, `ADOPT_MIN_PSNR`, `ALLOW_INCOMPLETE_GROUPS`.
- **Verification:** `VERIFY_ROUNDTRIP`, `VERIFY_LOSSY_MIN_MEAN_RATIO`, `VERIFY_LOSSY_MIN_PSNR`, `MASTER_MAX_DISTANCE`.
- **What is written or repaired:** `STRIP_METADATA`, `EMBED_ICC_IN_JXL`, `AUTO_REPAIR_JBRD`.
- **The recompressor's policies against a lossy re-encode:** `ON_UNKNOWN`, `ON_REGENERATION`, `JBRD_POLICY`, `KEEP_SMALLER`.

Which checks cost time, and what turning one off risks: [speed and checks](speed_and_checks.md#checks-the-settings-file-cannot-turn-off).

## Quality and encoding

What goes into the file: distance, effort, bit depth. A master's distance is chosen per class of TIFF (see the encoder rows).

| Setting | Flag | Scripts | Default | What it does | Where | More |
|---|---|---|---|---|---|---|
| `CJXL_DISTANCE` | `--distance` | E | `0.1` | Quality of a master: 0 is lossless, 0.1 near-lossless, higher is smaller and lossier. A lossy distance below the cjxl's floor encodes as the floor (libjxl 0.12 and 0.13: 0.05; 0.11: 0.01; another version: not tested, judged as 0.05) | overlay | [which distance](guide_archive_tiffs.md#which-distance) |
| `CJXL_DISTANCE` | `--distance` | R | `1.0` | Distance of the recompressed copy (0 to 25): the recompressor exists to make smaller copies | overlay | [recompress an archive smaller](guide_copies.md#recompress-an-archive-smaller) |
| — | `--distance` | T | `1.0` | Distance of a lossy JPEG or PNG to JXL encode (0 is lossless) | flag | [lossy instead](guide_jpeg_archive.md#lossy-instead) |
| `CJXL_EFFORT` | `--effort` | E T R | `7` | Compression effort, 1 to 10: file size and time, not quality | overlay · speed | [effort 7 or 9](file_sizes.md#effort-7-or-9) |
| `CJXL_MODULAR` | `--modular` | E | `False` | Use the Modular encoder for lossy output (`on`): for screenshots and graphics, not photos | overlay | [encoder options](README_jxl_tiff_encoder.md#options) |
| `CJXL_BUFFERING` | — | T | `None` | cjxl buffering level for lossy pixel encodes (libjxl 0.12 or later); `None` leaves it to cjxl; no flag | overlay · speed | [recompressor memory](README_jxl_recompressor.md#memory-and---workers) |
| `CJXL_BUFFERING` | `--buffering` | E R | `None` | cjxl buffering level (libjxl 0.12 or later): `None` leaves it to cjxl, 0 best compression and much more memory, 1 to 3 always stream | overlay · speed | [streaming vs whole-image](README_jxl_recompressor.md#streaming-vs-whole-image-what---buffering-1-costs-measured) |
| `EIGHT_BIT_DISTANCE` | `--eight-bit-distance` | E | `"auto"` | Distance for 8-bit TIFFs that are not film scans: `"auto"` is lossless up to EIGHT_BIT_LOSSLESS_UP_TO, `"same"` uses the run's distance, or a number | script | [film scans and 8-bit TIFFs](guide_archive_tiffs.md#film-scans-and-8-bit-tiffs) |
| `EIGHT_BIT_LOSSLESS_UP_TO` | — | E | `0.1` | Highest run distance at which `"auto"` still archives an 8-bit TIFF lossless | script | [film scans and 8-bit TIFFs](guide_archive_tiffs.md#film-scans-and-8-bit-tiffs) |
| `JPEG_DEFAULT_QUALITY` | `--quality` | T | `95` | Quality (1 to 100) of a JPEG written from a JXL by the lossy path | overlay | [JPEG or PNG for sharing](guide_copies.md#jpeg-or-png-for-sharing) |
| `PNG_DEFAULT_BIT_DEPTH` | `--bit-depth` | T | `16` | Bit depth (8 or 16) of a PNG written from a JXL when `--bit-depth` is not given; an 8-bit master always gives an 8-bit PNG then | overlay | [JPEG or PNG for sharing](guide_copies.md#jpeg-or-png-for-sharing) |
| `DJXL_OUTPUT_DEPTH` | `--depth` | D | `16` | Bit depth of the TIFF written from a JXL (8 or 16) | overlay | [get the TIFF back](guide_archive_tiffs.md#get-the-tiff-back) |
| `TIFF_COMPRESSION` | `--compression` | D | `"zip"` | TIFF compression: `"zip"`, `"lzw"` or `"uncompressed"` (the flag also takes `none`) | overlay | [decoder options](README_jxl_tiff_decoder.md#options) |
| `DEPTH_POLICY` | `--depth-policy` | D | `"preserve_original"` | Bit depth per page: `"preserve_original"` keeps each page's own, `"force16"` writes 16-bit, `"preserve_thumbnails"` restores 8-bit thumbnails only | overlay | [get the TIFF back](guide_archive_tiffs.md#get-the-tiff-back) |
| `FORCE_CONTAINER_FOR_LOSSY` | — | T | `True` | Wrap a lossy JXL in the container format, so ExifTool can write its metadata and IrfanView can show the EXIF | overlay | [transcoder options](README_jxl_jpeg_transcoder.md#options) |
| — | `--format` | T | — | What a JXL decodes to: `jpeg` (or `jpg`) or `png` | flag | [JPEG or PNG for sharing](guide_copies.md#jpeg-or-png-for-sharing) |

## Where outputs go

The folder names and suffixes the modes use, and what each mode anchors on. Every mode, with an example for each, is in [the modes at a glance](modes.md#the-modes-at-a-glance).

| Setting | Flag | Scripts | Default | What it does | Where | More |
|---|---|---|---|---|---|---|
| — | `--mode` | E D R | `0` | Where the outputs go, 0 to 8: the same nine modes in every script | flag | [the modes at a glance](modes.md#the-modes-at-a-glance) |
| — | `--mode` | T | — | The same modes; when not given, TRANSCODE_DEFAULT_MODE or CONVERT_DEFAULT_MODE decides (both 0) | flag | [the modes at a glance](modes.md#the-modes-at-a-glance) |
| `TRANSCODE_DEFAULT_MODE` | — | T | `0` | Mode used when `--mode` is not given, for the lossless JPEG and JXL transcode | script | [the modes at a glance](modes.md#the-modes-at-a-glance) |
| `CONVERT_DEFAULT_MODE` | — | T | `0` | Mode used when `--mode` is not given, for the lossy convert path | script | [the modes at a glance](modes.md#the-modes-at-a-glance) |
| `CONVERTED_JXL_FOLDER` | — | E T | `"converted_jxl"` | Mode 1: subfolder made inside each source folder for the JXLs | overlay | [folder names per script](modes.md#folder-names-per-script) |
| `CONVERTED_JXL_FOLDER` | — | R | `"recompressed_jxl"` | Mode 1: subfolder made inside the input folder | overlay | [folder names per script](modes.md#folder-names-per-script) |
| `CONVERTED_TIFF_FOLDER` | — | D | `"converted_tiff"` | Mode 1: subfolder made inside each JXL folder for the TIFFs | overlay | [folder names per script](modes.md#folder-names-per-script) |
| `RECOVERED_JPEG_FOLDER` | — | T | `"recovered_jpeg"` | Mode 1, JXL to JPEG: subfolder for the recovered JPEGs | overlay | [folder names per script](modes.md#folder-names-per-script) |
| `CONVERT_OUTPUT_FOLDER` | `--output-name` | T | `""` | Modes 1 and 3 of the lossy convert path: the output folder's name; empty uses the direction's own folder (`converted_jxl` for a JXL written, `recovered_jpeg` for a JPEG or PNG) | overlay | [folder names per script](modes.md#folder-names-per-script) |
| `CONVERT_OUTPUT_SUFFIX` | `--output-suffix` | T | `""` | Mode 2 of the lossy convert path: put outputs in `<folder><suffix>` sibling folders; empty writes flat into the input root | overlay | [folder names per script](modes.md#folder-names-per-script) |
| `JXL_FOLDER_NAME` | — | E | `"JXL_16bits"` | Modes 3 and 5: the folder made for the JXLs | overlay | [folder names per script](modes.md#folder-names-per-script) |
| `JXL_FOLDER_NAME` | — | R | `"JXL_recompressed"` | Modes 3 and 5: the folder made for the recompressed JXLs | overlay | [folder names per script](modes.md#folder-names-per-script) |
| `TIFF_FOLDER_NAME` | — | D | `"TIFF_16bits"` | Modes 3 and 5: the folder made for the TIFFs | overlay | [folder names per script](modes.md#folder-names-per-script) |
| `JXL_SIBLING_FOLDER` | — | T | `"JXL_jpeg"` | Mode 5, JPEG to JXL: the sibling folder for the JXLs | overlay | [folder names per script](modes.md#folder-names-per-script) |
| `JPEG_SIBLING_FOLDER` | — | T | `"JPEG_recovered"` | Mode 5, JXL to JPEG: the sibling folder for the recovered JPEGs | overlay | [folder names per script](modes.md#folder-names-per-script) |
| `TIFF_SUFFIX_TO_REPLACE` | — | E | `"TIFF"` | Mode 4: the word in a TIFF folder's name that JXL_SUFFIX_REPLACE replaces (case-insensitive) | overlay | [folder names per script](modes.md#folder-names-per-script) |
| `JXL_SUFFIX_REPLACE` | — | E T | `"JXL"` | Mode 4: the word that takes its place in the output folder's name | overlay | [folder names per script](modes.md#folder-names-per-script) |
| `JXL_SUFFIX_REPLACE` | — | R | `"JXL_small"` | Mode 4: the word that takes its place in the output folder's name (`_JXL_small` is appended when the folder has no such word) | overlay | [folder names per script](modes.md#folder-names-per-script) |
| `JXL_SUFFIX_TO_REPLACE` | — | D T R | `"JXL"` | Mode 4: the word in a JXL folder's name that the output's word replaces | overlay | [folder names per script](modes.md#folder-names-per-script) |
| `TIFF_SUFFIX_REPLACE` | — | D | `"TIFF"` | Mode 4: the word that takes its place in the TIFF folder's name | overlay | [folder names per script](modes.md#folder-names-per-script) |
| `JPEG_SUFFIX_TO_REPLACE` | — | T | `"JPEG"` | Mode 4, JPEG to JXL: the word in a JPEG folder's name that JXL_SUFFIX_REPLACE replaces | overlay | [folder names per script](modes.md#folder-names-per-script) |
| `JPEG_SUFFIX_REPLACE_DEC` | — | T | `"JPEG_recovered"` | Mode 4, JXL to JPEG: the word that takes its place in the JPEG folder's name | overlay | [folder names per script](modes.md#folder-names-per-script) |
| `EXPORT_MARKER` | `--export-marker` | E D T R | `"_EXPORT"` | Folder name that anchors modes 6 and 7 | overlay | [modes 6 and 7](modes.md#modes-6-and-7) |
| `EXPORT_JXL_FOLDER` | `--export-jxl-folder` | E | `"16B_JXL"` | Modes 6 and 7: output folder made under the marker | overlay | [modes 6 and 7](modes.md#modes-6-and-7) |
| `EXPORT_JXL_FOLDER` | `--export-jxl-folder` | R | `"16B_JXL_small"` | Modes 6 and 7: output folder made under the marker | overlay | [modes 6 and 7](modes.md#modes-6-and-7) |
| `EXPORT_JXL_FOLDER` | — | T | `"JXL_jpeg"` | Modes 6 and 7, JPEG to JXL: output folder made under the marker (no flag) | overlay | [modes 6 and 7](modes.md#modes-6-and-7) |
| `EXPORT_JPEG_FOLDER` | `--export-jpeg-folder` | T | `"JPEG_recovered"` | Modes 6 and 7, JXL to JPEG or PNG: output folder made under the marker | overlay | [modes 6 and 7](modes.md#modes-6-and-7) |
| `EXPORT_TIFF_FOLDER` | — | D | `"16B_TIFF"` | Modes 6 and 7: output folder made under the marker | overlay | [modes 6 and 7](modes.md#modes-6-and-7) |
| `EXPORT_TIFF_SUBFOLDER` | `--export-subfolder` | E | `""` | Mode 7: only TIFFs in this subfolder of the marker folder; empty means all subfolders | overlay | [modes 6 and 7](modes.md#modes-6-and-7) |
| `EXPORT_JXL_SUBFOLDER` | `--export-subfolder` | D R | `""` | Mode 7: only JXLs in this subfolder of the marker folder; empty means all subfolders | overlay | [modes 6 and 7](modes.md#modes-6-and-7) |
| `EXPORT_JPEG_SUBFOLDER` | `--export-subfolder` | T | `""` | Mode 7: only files in this subfolder of the marker folder; empty means all subfolders | overlay | [modes 6 and 7](modes.md#modes-6-and-7) |
| `EXCLUDE_FOLDERS` | `--exclude-folders` | E D | `()` | Folder names left out of discovery in every mode; the flag takes names separated by `;`. Up to 3.0.0-beta1 only the flag has an effect, not the setting | script | [leaving folders out](modes.md#leaving-folders-out) |
| — | `--link` | E D T R | none | Modes 6 and 7: `--link leave "<link>" "<where it leads>"` leaves a link out, so that it no longer ends the run with exit code 1 | flag | [links in the library](modes.md#modes-6-and-7) |
| — | `--links` | E D T R | none | The same for many links: a JSON file with the answers. The menu and the window hand over `.jxl_photo_links.json` beside the menu's settings, if it is there | flag | [links in the library](modes.md#modes-6-and-7) |
| — | `--keep-folders` | E D T R | off | Mode 2 with an output folder: keep the subfolders of the input there | flag | [keeping the subfolders](modes.md#keeping-the-subfolders-in-mode-2) |
| — | `--rename-from` | T R | `""` | Text to replace in each output file name (literal, case-sensitive, first occurrence, extension untouched) | flag | [names and folders](guide_copies.md#names-and-folders) |
| — | `--rename-to` | T R | `""` | The replacement for `--rename-from` (may be empty) | flag | [names and folders](guide_copies.md#names-and-folders) |

## Re-runs and existing outputs

What a script does with an output that already exists, and the recompressor's policies for a file it would re-encode lossy.

| Setting | Flag | Scripts | Default | What it does | Where | More |
|---|---|---|---|---|---|---|
| `OVERWRITE` | `--overwrite` | E D R | `"smart"` | Existing outputs: `False` skips them, `True` overwrites all, `"smart"` redoes those older than their source (the same as `--sync`); `--overwrite` sets `True` | **safety** | [what a re-run redoes](behavior_and_limitations.md#what-a-re-run-redoes) |
| — | `--sync` | E D T R | off | Redo only outputs that are older than their source | flag | [what a re-run redoes](behavior_and_limitations.md#what-a-re-run-redoes) |
| — | `--overwrite` | T W | off | T: overwrite existing outputs (the transcoder skips them by default). W: with `--run-preset`, overwrite instead of syncing | flag | [what a re-run redoes](behavior_and_limitations.md#what-a-re-run-redoes) |
| `OVERWRITE_GUARD` | `--no-overwrite-guard` | E D T R | `True` | Refuse to overwrite an output whose marker names another source (a renamed or moved folder reads that way too) | **safety** | [the overwrite guard](behavior_and_limitations.md#renamed-folders-and-the-overwrite-guard) |
| `NEW_EXPORT` | `--new-export` | T | `"refuse"` | JPEG to JXL without loss: a JPEG exported again, where its JXL is the exact archive of the export before it. `"refuse"` keeps that JXL (exit 1), `"replace"` moves it whole into `jxl-photo set aside` and writes the new one, only when capture time, size in pixels and scene are the same | **safety** | [a JPEG exported again](behavior_and_limitations.md#a-jpeg-exported-again) |
| — | `--new-export-yes` | T | — | Beside `--new-export replace`, a number typed by hand: says yes to as many JXLs replaced at once, where ten or more and over half would be | flag | [a JPEG exported again](behavior_and_limitations.md#a-jpeg-exported-again) |
| `UNDATED_OTHER_SCENE` | `--undated-other-scene` | E D T R | `"refuse"` | In a run that deletes: an existing output that is not proven to hold its source's photo, where no camera wrote the capture time of both (scans). `"refuse"` keeps both files (exit 1), `"replace"` writes over the older one and names it in the log | **safety** | [another photo of the same name](behavior_and_limitations.md#another-photo-of-the-same-name) |
| `PROVENANCE_CHECK` | `--provenance` | E D T R | `"path"` | How an existing output is matched to its source: `"path"` (recorded location), `"content"` (or the bytes: survives moved folders); the encoder also has `"adopt"` | **safety** | [the overwrite guard](behavior_and_limitations.md#renamed-folders-and-the-overwrite-guard) |
| `ADOPT_SCAN` | `--no-adopt-scan` | E | `True` | With `adopt`, prove an unmarked archive against its TIFF before stamping it (`--no-adopt-scan` trusts the pairing) | **safety** | [the overwrite guard](behavior_and_limitations.md#renamed-folders-and-the-overwrite-guard) |
| `ADOPT_MIN_PSNR` | — | E | `35.0` | With `adopt`, the dB a lossy unmarked archive must reach against its TIFF (a lossless one must match exactly) | **safety** | [encoder settings](README_jxl_tiff_encoder.md#settings) |
| — | `--restamp-then-sync` | E | off | Fix the recorded path of masters whose folder was renamed or moved, then carry on as `--sync` | flag · speed | [what a re-run redoes](behavior_and_limitations.md#what-a-re-run-redoes) |
| `ON_DOWNGRADE` | `--on-downgrade` | R | `"ask"` | Request cannot gain anything (same or lower distance than a lossy source): `ask`, `copy`, `skip` or `convert` | overlay | [recompressor settings](README_jxl_recompressor.md#settings) |
| `ON_REGENERATION` | `--on-regeneration` | R | `"ask"` | Request would add another lossy generation to a file already at gen 2 or more: `ask`, `copy`, `skip` or `convert` | **safety** | [recompressor settings](README_jxl_recompressor.md#settings) |
| `ON_UNKNOWN` | `--on-unknown` | R | `"convert"` | File has no encode record, so nothing can be compared: `ask`, `copy`, `skip` or `convert` | **safety** | [recompressor settings](README_jxl_recompressor.md#settings) |
| `ON_SCAN` | `--on-scan` | R | `"copy"` | A film scan would be re-encoded lossy: `ask`, `copy`, `skip` or `convert` (lossless requests and derivatives are never affected) | overlay | [recompressor settings](README_jxl_recompressor.md#settings) |
| `JBRD_POLICY` | `--jbrd-policy` | R | `"copy"` | A JXL that holds a JPEG's bit-exact archive (jbrd box): `copy` it verbatim, `skip` it or `convert` it (the JPEG recovery is then lost) | **safety** | [recompressor settings](README_jxl_recompressor.md#settings) |
| `KEEP_SMALLER` | `--no-keep-smaller` | R | `True` | When the re-encode is not smaller than the source, keep a verbatim copy of the source (`--no-keep-smaller` keeps the re-encode) | **safety** | [recompressor settings](README_jxl_recompressor.md#settings) |
| `REDERIVE_ON_ENCODE_CHANGE` | `--rederive-on-encode-change`, `--no-rederive-on-encode-change` | R | `True` | Derivatives: make an existing one again when its recorded distance or effort differs from this run's | overlay | [what a re-run redoes](guide_copies.md#what-a-re-run-redoes) |
| `REDERIVE_ON_LOWER_EFFORT` | `--rederive-on-lower-effort`, `--no-rederive-on-lower-effort` | R | `False` | Derivatives: also make one again when this run's effort is lower at the same distance | overlay | [what a re-run redoes](guide_copies.md#what-a-re-run-redoes) |

## Deleting and verification

Nothing is deleted unless `--delete-source` is given. The checks that stand between a file and the loss of its original are in [what each conversion proves before it deletes](guide_delete_safely.md#what-each-conversion-proves-before-it-deletes).

| Setting | Flag | Scripts | Default | What it does | Where | More |
|---|---|---|---|---|---|---|
| `DELETE_SOURCE` | `--delete-source` | E D T R | `False` | Delete each source after a verified conversion, in every mode; irreversible | **safety** | [what each conversion proves](guide_delete_safely.md#what-each-conversion-proves-before-it-deletes) |
| `DELETE_SKIPPED` | `--delete-skipped` | E D T R | `False` | With a delete: also delete sources whose output already exists and proves itself (finishes an interrupted archive) | **safety** | [finishing an interrupted archive](guide_delete_safely.md#finishing-an-interrupted-archive) |
| `DELETE_CONFIRM` | `--delete-confirm-off` | E D T R | `True` | Ask for confirmation before deleting; `--delete-confirm-off` is for programs that already asked | **safety** | [the confirmation](guide_delete_safely.md#the-confirmation) |
| `DELETE_SOURCE_REQUIRE_MD5` | — | T | `True` | JPEG to JXL: a JPEG is deleted only when its `checksums.md5` line exists; `False` relies on the reconstruction alone (the decode direction always needs the line) | **safety** | [the checksum file](guide_jpeg_archive.md#the-checksum-file) |
| `STORE_MD5` | `--no-md5` | T | `True` | Write the JPEG's MD5 to `checksums.md5` when archiving; `--no-md5` stops that | **safety** · speed | [the checksum file](guide_jpeg_archive.md#the-checksum-file) |
| — | `--no-verify` | T | off | Do not compare a recovered JPEG with its checksum line; a deleting run then keeps the JXL | flag · speed | [the checksum file](guide_jpeg_archive.md#the-checksum-file) |
| `VERIFY_ROUNDTRIP` | `--verify-roundtrip` | E | `True` | Before deleting a TIFF, decode its JXL and compare the pixels; the flag also checks every page of a run that does not delete | **safety** · speed | [what the checks cost](guide_delete_safely.md#what-the-checks-cost) |
| `VERIFY_ROUNDTRIP` | — | R | `True` | Before deleting or replacing in place, decode both files and compare the pixels (no flag turns it off) | **safety** · speed | [what the checks cost](guide_delete_safely.md#what-the-checks-cost) |
| — | `--verify-roundtrip` | R | off | Check every re-encode of the run by decoding both sides, whatever VERIFY_ROUNDTRIP says | flag · speed | [what the checks cost](guide_delete_safely.md#what-the-checks-cost) |
| `VERIFY_LOSSY_MIN_MEAN_RATIO` | — | E T R | `0.7` | Lossy pixel check: decoded mean over source mean must stay within this factor in both directions | **safety** | [what each conversion proves](guide_delete_safely.md#what-each-conversion-proves-before-it-deletes) |
| `VERIFY_LOSSY_MIN_PSNR` | — | E R | `20.0` | Lossy pixel check: the lowest PSNR in dB that still counts as the same picture. The encoder and the recompressor ask more of a master by its distance: 32 dB up to distance 0.1, 25 dB up to 0.25, 22 dB up to 0.5 and 20 dB above (never below `VERIFY_LOSSY_MIN_PSNR`) | **safety** | [what each conversion proves](guide_delete_safely.md#what-each-conversion-proves-before-it-deletes) |
| `VERIFY_LOSSY_MIN_PSNR` | — | T | `25.0` | The same check of a JPEG or PNG against its lossy JXL; above distance 1 the floor is 18 dB at most | **safety** | [what each conversion proves](guide_delete_safely.md#what-each-conversion-proves-before-it-deletes) |
| `MASTER_MAX_DISTANCE` | — | E | `0.1` | Highest distance at which a JXL may replace its TIFF; a TIFF archived above it is kept (no flag) | **safety** | [above distance 0.1](behavior_and_limitations.md#above-distance-01---delete-source-keeps-the-tiff) |
| `ALLOW_INCOMPLETE_GROUPS` | `--allow-incomplete-groups` | D | `False` | With a delete: delete the JXLs of a multi-page split even when some pages are missing | **safety** | [what is never deleted](guide_delete_safely.md#what-is-never-deleted) |
| `ON_IMPERFECT` | `--on-imperfect` | E T | `"list"` | A photo that does not become a perfect JXL: `list` names it only; `complete` also sends its original into the JXL's folder when part of the picture is left out or there is no JXL; `all` also when only metadata is left out. Copied: the source stays, also in a run that deletes, unless the encoder is given `--move-originals`. JPEG/PNG/TIFF to JXL only | script | [the complete destination](guide_complete_destination.md) |
| — | `--on-left-out` | E T | — | Only metadata left out: `list` or `send`, over what `--on-imperfect` says | flag | [the complete destination](guide_complete_destination.md#one-class-at-a-time) |
| — | `--on-content-out` | E T | — | Part of the picture left out: `list` or `send`, over what `--on-imperfect` says | flag | [the complete destination](guide_complete_destination.md#one-class-at-a-time) |
| — | `--on-failed` | E T | — | No JXL (an unexpected metadata difference, the pixel check, a damaged or unsupported source): `list` or `send`, over what `--on-imperfect` says | flag | [the complete destination](guide_complete_destination.md#one-class-at-a-time) |
| — | `--move-originals` | E | off | With `--delete-source` and a class sent: once the original is in its JXL's folder, compared byte for byte and recorded, its TIFF is deleted (never a rename). No setting at the top of the script; in the wizard the *Imperfect photos* row's `[m]` (with `[D]`), saved in a preset as `advanced.move_originals` | flag | [copied or moved](guide_complete_destination.md#copied-or-moved) |

## Colour

How the ICC profile travels and how a decode or a copy converts colour.

| Setting | Flag | Scripts | Default | What it does | Where | More |
|---|---|---|---|---|---|---|
| `ICC_PNG_STRATEGY` | `--icc-png-strategy` | E | `"cautious"` | Lossy encodes only: whether the PNG handed to cjxl carries the ICC profile: `"cautious"` tests each new profile once and caches the verdict | overlay · speed | [scanner profiles](behavior_and_limitations.md#scanner-icc-profiles-and-lossy-encoding) |
| `ICC_PROBLEMATIC_SIZE_THRESHOLD` | — | E | `51200` | With `"heuristic"`: profiles larger than this many bytes are not embedded in the PNG | overlay | [encoder settings](README_jxl_tiff_encoder.md#settings) |
| `ICC_CACHE_DIR_OVERRIDE` | `--icc-cache-dir` | E | `None` | Folder of the cautious test's cache (`None` uses the per-user default) | script | [encoder options](README_jxl_tiff_encoder.md#options) |
| `D50_PATCH_MODE` | `--d50-patch` | E | `"off"` | Rewrite the illuminant in the header of the profile handed to cjxl: `"off"` never, `"auto"` only a near miss of D50 (Kodak's ProPhoto), `"on"` always; the XMP copy stays the original | overlay | [encoder options](README_jxl_tiff_encoder.md#options) |
| `EMBED_ICC_IN_JXL` | — | E | `True` | Keep the original ICC profile byte for byte in the JXL's XMP, so a decode can restore it | **safety** | [what is kept](guide_archive_tiffs.md#what-is-kept) |
| `CLEANUP_XMP_ICC_MARKER` | — | E | `False` | Remove legacy ICC markers from the XMP | overlay | [encoder settings](README_jxl_tiff_encoder.md#settings) |
| `CLEANUP_XMP_ICC_MARKER` | `--no-icc-cleanup` | D | `True` | Remove the ICC copy from the TIFF's XMP after the profile is restored (`--no-icc-cleanup` keeps it) | overlay | [decoder settings](README_jxl_tiff_decoder.md#settings) |
| `USE_MATRIX_MODE` | `--matrix` | D | `False` | Decode with the Matrix mode (linear decode plus LittleCMS) | script | [decoder options](README_jxl_tiff_decoder.md#options) |
| `FORCE_BASIC_MODE` | `--basic` | D | `False` | Decode with the Basic mode (the ICC profile from the JXL itself) | script | [decoder options](README_jxl_tiff_decoder.md#options) |
| `FORCE_NONE_MODE` | `--none` | D | `False` | Decode with the None mode (no ICC handling; EXIF only, and one mark that the TIFF is a reduced copy) | script | [decoder options](README_jxl_tiff_decoder.md#options) |
| — | `--target-icc` | D | — | Convert the TIFF to another profile: a file path or `sRGB` | flag | [decoder options](README_jxl_tiff_decoder.md#options) |
| — | `--icc-profile` | T | — | Convert a JPEG or PNG made from a JXL to a profile (`sRGB`, `AdobeRGB` or a file); needs ImageMagick | flag | [colour conversion](guide_copies.md#colour-conversion) |
| — | `--to-srgb` | T | off | Shortcut for `--icc-profile sRGB` | flag | [colour conversion](guide_copies.md#colour-conversion) |
| `OUTPUT_ICC` | `--output-icc` | R | `None` | Make a colour-converted 16-bit derivative: `"sRGB"`, `"AdobeRGB"` or the path of an RGB profile; never in place, never deletes | script | [colour conversion](guide_copies.md#colour-conversion) |
| `FAST_COLOR_CONVERSION` | — | R | `True` | Convert plain matrix and curve profiles in Python instead of with ImageMagick | overlay · speed | [recompressor settings](README_jxl_recompressor.md#settings) |

## Multi-page TIFFs, thumbnails and scans

Split pages, thumbnail pages, the JPEG preview of a decoded TIFF and the rules for film scans.

| Setting | Flag | Scripts | Default | What it does | Where | More |
|---|---|---|---|---|---|---|
| `MULTIPAGE_TIFF_MODE` | `--multipage-mode` | E | `"split"` | Pages of a multi-page TIFF: `"split"` (one JXL per page), `"ignore"` (page 0 only), `"skip"` or `"split_all"` | overlay | [encoder options](README_jxl_tiff_encoder.md#options) |
| `THUMBNAIL_MODE` | `--thumbnail-mode` | E | `"auto"` | Thumbnail pages when splitting: `"auto"`, `"scans"`, `"exclude"` or `"include"` | overlay | [encoder options](README_jxl_tiff_encoder.md#options) |
| `THUMBNAIL_DROP_SOFTWARE` | — | E | `("Capture One",)` | With `"auto"`: programs whose embedded thumbnail page is left out (matched in the Software tag) | overlay | [encoder options](README_jxl_tiff_encoder.md#options) |
| `THUMBNAIL_SUFFIX` | `--thumbnail-suffix` | E D | `"_thumbnail"` | Suffix of thumbnail JXLs: written by the encoder, recognised by the decoder (the two must agree) | overlay | [encoder options](README_jxl_tiff_encoder.md#options) |
| `WARN_DISCARDED_THUMBNAILS` | `--warn-thumbnail-discard` | E | `False` | With `exclude`: warn once per file whose thumbnail is dropped, not only once in the summary | overlay | [encoder options](README_jxl_tiff_encoder.md#options) |
| `THUMBNAIL_HANDLING` | `--thumbnail-handling` | D | `"include"` | Thumbnail JXLs when rebuilding a TIFF: `"include"` or `"ignore"` (`"generate"` is accepted but not implemented) | overlay | [decoder options](README_jxl_tiff_decoder.md#options) |
| `RECONSTRUCT_MULTIPAGE` | `--no-reconstruct-multipage` | D | `True` | Rejoin the pages of a split into one TIFF (`--no-reconstruct-multipage` writes one TIFF per JXL) | overlay | [decoder options](README_jxl_tiff_decoder.md#options) |
| `SCANNER_SOFTWARE` | — | E R | SilverFast, VueScan, Epson Scan, Nikon Scan, FlexColor, Frontier, EZ Controller, ScanGear, Plustek | Programs whose Software tag marks a film scan (matched anywhere in the tag, case-insensitive) | overlay | [film scans and 8-bit TIFFs](guide_archive_tiffs.md#film-scans-and-8-bit-tiffs) |
| `SCAN_DISTANCE` | `--scan-distance` | E | `0.0` | Distance for film scans: 0 is lossless; `None` uses the run's distance | overlay | [film scans and 8-bit TIFFs](guide_archive_tiffs.md#film-scans-and-8-bit-tiffs) |
| `SCAN_SCOPE` | `--scan-scope` | E R | `"all"` | Which scans the scan rules cover: `"all"` or `"raw"` only | overlay | [film scans and 8-bit TIFFs](guide_archive_tiffs.md#film-scans-and-8-bit-tiffs) |
| `ADD_JPEG_PREVIEW` | `--no-preview` | D | `True` | Add a JPEG preview page to the TIFF (`--no-preview` leaves it out) | overlay · speed | [decoder options](README_jxl_tiff_decoder.md#options) |
| `JPEG_PREVIEW_SIZE` | — | D | `256` | Longest side of that preview, in pixels | overlay | [decoder options](README_jxl_tiff_decoder.md#options) |

## Metadata

What is written into the files besides pixels. [Every field](metadata_written.md#the-fields-at-a-glance).

| Setting | Flag | Scripts | Default | What it does | Where | More |
|---|---|---|---|---|---|---|
| `ENCODE_TAG_MODE` | `--encode-tag` | E R | `"history"` | Where a visible copy of the encode record goes: `"history"` (none), `"comment"`, `"title"`, `"software"` or `"off"` | overlay | [the encode record](metadata_written.md#the-encode-record) |
| `STRIP_METADATA` | `--strip` | E | `False` | Write no EXIF or XMP into the JXL (the encode record stays). Refused with `--delete-source` (exit 2) | **safety** | [metadata written](metadata_written.md#the-fields-at-a-glance) |
| `EXPLORER_THUMBNAIL` | `--explorer-thumbnail` | E R | `"auto"` | Small JPEG stored in the JXL for jxl-thumb: `"auto"`, `"on"` or `"off"` | overlay · speed | [Explorer thumbnails](messages.md#viewers) |
| `EXPLORER_THUMBNAIL_SIZE` | — | E R | `768` | Longest side of that thumbnail, in pixels | overlay | [Explorer thumbnails](messages.md#viewers) |
| `EXPLORER_THUMBNAIL_MAX_SHARE` | — | E R | `0.1` | No thumbnail when it would be more than this share of the file | overlay | [Explorer thumbnails](messages.md#viewers) |
| — | `--embed-thumbnail` | E | off | Deprecated and ignored; see `--explorer-thumbnail` | flag | [Explorer thumbnails](messages.md#viewers) |
| `COMPRESS_METADATA_BOXES` | `--compress-metadata` | T | `False` | Store the EXIF and XMP copied from a JPEG or PNG (lossless and lossy routes) Brotli-compressed; IrfanView then shows no EXIF | overlay | [Windows Explorer and IrfanView](messages.md#viewers) |
| `JPEG_ORIENTATION` | `--jpeg-orientation` | T | `"original"` | A JPEG made from a rotated one: `"original"` (as the camera wrote it) or `"upright"` | overlay | [rotated JPEGs](guide_jpeg_archive.md#rotated-jpegs) |
| `PRIVATE_TAG_MAX_BYTES` | — | E | `4096` | Largest private TIFF tag the encoder carries as a marker; a larger one rides in the tag box (`PRIVATE_TAG_BOX_MAX_BYTES`) (the IPTC block is carried whatever its size) | script | [metadata written](metadata_written.md#the-fields-at-a-glance) |
| `PRIVATE_TAG_BOX_MAX_BYTES` | — | E | `67108864` | Largest private TIFF tag or Photoshop image resource block (34377) the encoder carries in its tag box (a `uuid` box of the master, written back by the decoder byte for byte); a page with a larger private tag keeps none of its private tags, and such a TIFF is never deleted | script | [metadata written](metadata_written.md#the-fields-at-a-glance) |
| `IPTC_TO_XMP_FILL` | — | E | 15 IPTC to XMP field pairs | The 15 IPTC fields copied into the XMP when the XMP lacks them (keywords, caption, author, title, copyright, location and so on) | script | [IPTC copied into the XMP](metadata_written.md#iptc-copied-into-the-xmp) |
| `EXIFTOOL_IGNORE_MINOR` | `--exiftool-ignore-minor` | D R | `False` | Run ExifTool with `-m` so a JXL whose maker notes it cannot parse still decodes or recompresses; refused with a delete (and, in the recompressor, in place) | script | [decoder options](README_jxl_tiff_decoder.md#options), [recompressor options](README_jxl_recompressor.md#options) |

## Resize and sharpening

Copies made smaller or sharper. They are derivatives: never in place, never deleting, never a proof that a master is archived.

| Setting | Flag | Scripts | Default | What it does | Where | More |
|---|---|---|---|---|---|---|
| — | `--resize-long` | T R | — | Output long edge in pixels (aspect kept) | flag | [resize and sharpening](guide_copies.md#resize-and-sharpening) |
| — | `--resize-short` | T R | — | Output short edge in pixels | flag | [resize and sharpening](guide_copies.md#resize-and-sharpening) |
| — | `--resize-percent` | T R | — | Output size as a percentage of the source | flag | [resize and sharpening](guide_copies.md#resize-and-sharpening) |
| — | `--allow-upscale` | T R | off | Let a resize enlarge an image smaller than the target | flag | [resize and sharpening](guide_copies.md#resize-and-sharpening) |
| — | `--sharpen` | T R | `"none"` | Sharpen the output after the resize (Lab L channel only): `none`, `screen` or `print` | flag | [resize and sharpening](guide_copies.md#resize-and-sharpening) |
| — | `--sharpen-sigma` | T R | — | Override the preset's sigma, in pixels | flag | [resize and sharpening](guide_copies.md#resize-and-sharpening) |
| — | `--sharpen-gain` | T R | — | Override the preset's gain (1.0 is 100 %) | flag | [resize and sharpening](guide_copies.md#resize-and-sharpening) |
| — | `--sharpen-threshold` | T R | — | Override the preset's threshold (0 to 1) | flag | [resize and sharpening](guide_copies.md#resize-and-sharpening) |

## Speed, memory and disks

Rows marked `speed` change how long a run takes. What each one costs and risks: [speed and checks](speed_and_checks.md).

| Setting | Flag | Scripts | Default | What it does | Where | More |
|---|---|---|---|---|---|---|
| — | `--workers` | E D T R | computed | Parallel workers (the number of CPU threads, at most 16; the encoder and recompressor lower it when memory is short) | flag · speed | [what is worth changing](speed_and_checks.md#what-is-worth-changing) |
| `WORKER_MEMORY_FRACTION` | — | E R | `1.0` | Share of the memory budget the parallel encodes may use; 0 turns the cap off | overlay · speed | [memory and --workers](README_jxl_recompressor.md#memory-and---workers) |
| `WORKER_MEMORY_LIMIT` | — | E R | `"both"` | What that budget is: `"both"` (the smaller of commit and free RAM), `"commit"` or `"physical"` | overlay · speed | [memory and --workers](README_jxl_recompressor.md#memory-and---workers) |
| `USE_RAM_FOR_PNG` | `--no-ram`, `--ram` | E | `True` | Keep the PNG handed to cjxl in memory (`--no-ram` writes it to TEMP_DIR instead: less memory) | overlay · speed | [what can be turned off](speed_and_checks.md#what-can-be-turned-off) |
| — | `--no-ram` | T | off | Accepted for compatibility; no effect | flag | [what can be turned off](speed_and_checks.md#what-can-be-turned-off) |
| — | `--ram` | T | off | Accepted for compatibility; no effect | flag | [what can be turned off](speed_and_checks.md#what-can-be-turned-off) |
| `TEMP_DIR` | — | E D T R | `None` | Folder for small temporary files; `None` is the system's. No `%` in its path | overlay · speed | [what is worth changing](speed_and_checks.md#what-is-worth-changing) |
| `TEMP2_DIR` | `--staging` | E D T R | `None` | Staging folder: outputs are written there and moved to their destination (`--staging`) | overlay · speed | [what is worth changing](speed_and_checks.md#what-is-worth-changing) |
| `VERIFY_STAGING_COPY` | — | E D T R | `True` | Read back and compare a copy out of staging to another drive, in every run (a deleting run always compares) | overlay · speed | [what can be turned off](speed_and_checks.md#what-can-be-turned-off) |
| — | `--no-preflight` | E R | off | Skip the advisory space estimate before the run (E encodes a few small sample crops; R checks the free space) | flag · speed | [what can be turned off](speed_and_checks.md#what-can-be-turned-off) |
| `CJXL_TIMEOUT` | — | E R | `900` | Seconds allowed for one cjxl (or djxl) call; a timeout is an error for that file | overlay | [a run seems stuck or slow](messages.md#a-run-seems-stuck-or-slow) |
| `CODEC_TIMEOUT` | — | T | `900` | Seconds allowed for one cjxl, djxl or magick call | overlay | [a run seems stuck or slow](messages.md#a-run-seems-stuck-or-slow) |
| `DJXL_TIMEOUT` | — | D | `900` | Seconds allowed for one djxl call | overlay | [a run seems stuck or slow](messages.md#a-run-seems-stuck-or-slow) |
| `EXIFTOOL_TIMEOUT` | — | E D T R | `900` | Seconds allowed for one per-file ExifTool call (the codec's timeout unless changed) | overlay | [a run seems stuck or slow](messages.md#a-run-seems-stuck-or-slow) |
| `EXIFTOOL_BATCH_STALL` | — | E D T R | `180` | Planning reads: stop a batch when ExifTool has printed nothing for this many seconds | overlay | [a run seems stuck or slow](messages.md#a-run-seems-stuck-or-slow) |
| `EXIFTOOL_BATCH_TIMEOUT` | — | E D T R | `1800` | Planning reads: stop a batch after this many seconds in all | overlay | [a run seems stuck or slow](messages.md#a-run-seems-stuck-or-slow) |
| `EXIFTOOL_STAY_OPEN` | — | E D T R | `True` | Windows: keep ExifTool open and send it each file's commands, instead of starting it for each one | overlay · speed | [do not turn this off](speed_and_checks.md#do-not-turn-these-off) |
| `PIL_MAX_IMAGE_PIXELS` | — | E D | `None` | Pillow's decompression-bomb limit in pixels; `None` removes it | script | [encoder settings](README_jxl_tiff_encoder.md#settings) |

## Running

How a run starts and what it prints.

| Setting | Flag | Scripts | Default | What it does | Where | More |
|---|---|---|---|---|---|---|
| — | `--dry-run` | E D T R W | off | Show what a run would do; nothing is written | flag |  |
| — | `--serve` | E D T | off | Serve mode for another program: one JSON job per line on stdin, one answer per job; never deletes | flag | [serve mode](automation.md#serve-mode) |
| — | `--summary-json` | E D T R | off | Print one machine-readable summary line at the end (the wizard reads it) | flag | [summary for programs](automation.md#summary-for-programs) |
| — | `--version` | E D T R W | off | Print the version and exit | flag |  |
| — | `--decode` | T | off | Force the decode direction (JXL to JPEG or PNG) | flag | [transcoder options](README_jxl_jpeg_transcoder.md#options) |
| — | `--force-transcode` | T | off | Use the lossless transcode (JPEG and JXL, bit for bit) whatever the file | flag | [transcoder options](README_jxl_jpeg_transcoder.md#options) |
| — | `--force-convert` | T | off | Use the lossy convert path (with ICC support) whatever the file | flag | [transcoder options](README_jxl_jpeg_transcoder.md#options) |
| — | `--from-jpeg` | T | off | In a folder, take only JPEGs (PNGs are left alone) | flag | [transcoder options](README_jxl_jpeg_transcoder.md#options) |
| — | `--from-jxl` | T | off | In a folder, take only JXLs (JPEGs and PNGs are left alone) | flag | [transcoder options](README_jxl_jpeg_transcoder.md#options) |

## Maintenance

Modes that fix or clean something and encode nothing.

| Setting | Flag | Scripts | Default | What it does | Where | More |
|---|---|---|---|---|---|---|
| — | `--clean-staging` | E D T R | off | Before converting, delete staging leftovers from earlier runs (files touched in the last hour are left alone) | flag | [what is worth changing](speed_and_checks.md#what-is-worth-changing) |
| — | `--clear-icc-cache` | E | off | Clear the cautious ICC test's cache and exit | flag | [encoder options](README_jxl_tiff_encoder.md#options) |
| — | `--restamp-moved` | E | off | Fix the recorded source path of masters whose folder was renamed or moved; encodes nothing | flag | [encoder options](README_jxl_tiff_encoder.md#options) |
| — | `--repair-jbrd` | T | off | Audit JPEG archives written by v2.0.0 to v2.0.3 and repair the ones that no longer rebuild their JPEG | flag | [repair archives from old versions](guide_jpeg_archive.md#repair-archives-from-old-versions) |
| — | `--answer OUT` | T | off | With `--repair-jbrd --dry-run` only: also write what is known of each file to OUT (`.jsonl`), for programs | flag | [transcoder options](README_jxl_jpeg_transcoder.md#options) |
| `AUTO_REPAIR_JBRD` | `--auto-repair-jbrd` | T | `False` | When a JXL no longer rebuilds its JPEG, decode from a repaired copy (the JXL is not changed); that JXL is then never deleted | **safety** | [repair archives from old versions](guide_jpeg_archive.md#repair-archives-from-old-versions) |
| — | `--refresh-explorer-thumbnails` | R | off | Put the EXIF of existing JXLs where IrfanView reads it, and write, renew or (with `off`) remove their Explorer thumbnail, in place; with `--explorer-thumbnail keep` the EXIF only; encodes nothing | flag | [recompressor options](README_jxl_recompressor.md#options) |

## The wizard's own settings

The options of `jxl_photo.py` itself, and its saved defaults.

| Setting | Flag | Scripts | Default | What it does | Where | More |
|---|---|---|---|---|---|---|
| — | `--recheck` | W | off | Force the dependency check again | flag | [Settings (menu 9)](README_jxl_tools.md#settings-menu-9) |
| — | `--run-preset` | W | — | Run a saved preset without the menu, and exit | flag | [run a preset without the menu](automation.md#run-a-preset-without-the-menu) |
| — | `--list-presets` | W | off | List the saved presets and exit | flag | [run a preset without the menu](automation.md#run-a-preset-without-the-menu) |
| — | `--check` (setup) | W | off | `jxl_photo.py setup`: report what is wrong with the tools on PATH and ask nothing | flag | [install](install.md) |
| — | `--tools-dir` (setup) | W | — | `setup`: folder for the tested downloads (`%LOCALAPPDATA%\jxl-photo\tools`) | flag | [install](install.md) |
| — | `--apply-system-path` (setup) | W | — | `setup`: internal, used by the elevated step | flag | [install](install.md) |
| — | `--sha256` (setup) | W | — | `setup`: internal, used by the elevated step | flag | [install](install.md) |

Saved defaults of the wizard itself (Settings, menu 9 → 1). They live in `~/.jxl_tools_config.json`, or in a file of the same name next to the wizard when one is there (menu 9 → 4 moves it).

| Wizard setting | Default | What it does |
|---|---|---|
| Staging folder | none | Staging folder a job starts with |
| Workers | `4` | Workers the wizard sends to a job |
| Quality, effort, distance | the script's own | `JPEG_DEFAULT_QUALITY`, `CJXL_EFFORT` and the encoder's `CJXL_DISTANCE` until you choose another here; only a chosen value is saved |
| Export marker | `_EXPORT` | The marker a job sends for modes 6 and 7 (not the script's `EXPORT_MARKER`) |
| Explorer thumbnail tip | on | Show the menu's line about JXL thumbnails in Explorer |
| `child_idle_timeout_minutes` | `60` (at least `5`) | Minutes a script may print nothing before the wizard stops it as hung; file only |
| `check_for_updates` | on | Ask GitHub at most once a day whether a new release is out (menu 9 → 1 asks it). `JXLPHOTO_NO_UPDATE_CHECK` set to any non-empty value turns it off too |

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

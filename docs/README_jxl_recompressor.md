# jxl_recompressor.py

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

*This page is about the menu and the scripts. Using the window? [Find by task](README.md#i-want-to) leads to its pages.*

Batch **JXL → JXL**: makes a new JXL from one this toolkit wrote, keeping its ICC copy (`jxlphoto-iccprofile`), its EXIF, XMP and IPTC metadata, its provenance markers (`jxlphoto-*`) and its multi-page group markers. Two uses:

- **Copies from the masters**: a lighter 16-bit file, a colour-converted one (sRGB, Adobe RGB) or a resized and sharpened one, made again by itself when the master changes ([Derivatives](#derivatives-colour-conversion-resize-and-sharpening); the task guide is [guide_copies.md](guide_copies.md)).
- **Shrinking an archive**: taking `d=0.05` to `d=0.1` masters to `d=1.0` when storage runs short, in **one** generation of loss, not several.

This page is the reference for every option, setting and rule of the script. The menu of `jxl_photo.py` runs it for you ([wizard guide](README_jxl_tools.md)).

**On this page:** [At a glance](#at-a-glance) · [Settings](#settings) · [Options](#options) · [Output modes](#output-modes) · [What happens to each file](#how-it-decides-what-to-do-with-each-file) · [Metadata](#metadata) · [Deleting](#deleting-the-originals) · [Copies: colour, size, sharpening](#derivatives-colour-conversion-resize-and-sharpening) · [Renaming](#renaming-the-outputs---rename-from----rename-to) · [Memory](#memory-and---workers) · [Exit codes and logs](#exit-codes-logs-and-serve-mode)

## At a glance

- **Takes:** JXL files (a file, a folder, or a folder tree, by [mode](#output-modes)). It writes new `.jxl` files; the originals stay unless you pass `--delete-source`, or run in place (mode 8, or mode 0 without an output folder).
- **Decides before it encodes.** It reads the encode record of each file (`gen=N | cjxl d=X e=Y | ...`) and compares it with your request. A request that only costs another generation of loss is asked about, copied or skipped, depending on the policy ([How it decides](#how-it-decides-what-to-do-with-each-file)).
- **Safe by default.** A film scan is copied, not re-encoded lossy. A JPEG archive (jbrd) is copied. A re-encode that is not smaller becomes a verbatim copy. An existing output of another photo is refused. A derivative never replaces a master and never deletes anything.
- **Deleting is gated.** `--delete-source` removes a source only after its output is written, checked, matched to it and, for a re-encode, compared pixel by pixel ([Deleting the originals](#deleting-the-originals)).
- **Needs:**
  - `cjxl` and `exiftool` 12.71 or newer on PATH (metadata never goes through cjxl; it is copied with ExifTool);
  - `djxl`, for the pixel check, for Explorer thumbnails and for derivatives;
  - `numpy` and `imagecodecs`, for the pixel check (`--verify-roundtrip`, and every run that deletes its sources or replaces them in place);
  - ImageMagick (`magick`) and Pillow, for derivatives and thumbnails.

  Install steps: [install.md](install.md).

```powershell
# A folder, outputs in recompressed_jxl/ next to the sources
py jxl_recompressor.py D:\Photos\Archive --mode 1 --distance 1.0

# One file to a specific output folder
py jxl_recompressor.py photo.jxl D:\Smaller --mode 0 --distance 2.0

# Recursive, mirroring the tree: each subfolder gets its own JXL_recompressed/
py jxl_recompressor.py D:\Photos\Archive --mode 3 --distance 1.0

# Recursive into one flat folder (mode 2 writes everything into the output root)
py jxl_recompressor.py D:\Photos\Archive D:\Photos\Archive_small --mode 2 --distance 1.0

# Redo only what is newer than its output (this is also the default)
py jxl_recompressor.py D:\Photos\Archive --mode 1 --distance 1.0 --sync

# See what would happen, touching nothing
py jxl_recompressor.py D:\Photos\Archive --mode 1 --distance 1.0 --dry-run
```

A dry run prints one line per file (`RECOMPRESS`, `COPY`, `SKIP`, `DERIVE (<recipe>)` or `ERROR`) and exits 0.

## Settings

The defaults live at the top of `jxl_recompressor.py`; a flag changes one for a single run. Three ways to change a setting, and what each wins over, are in [settings.md](settings.md#three-ways-to-change-a-setting). **Where:** `overlay` means the settings file may change it; **safety** means it is never read from the settings file (set it with the flag, or edit the script: [why](settings.md#safety-settings)); `script` means only the top of the script; `speed` means it changes how long a run takes ([speed_and_checks.md](speed_and_checks.md)). Every setting of every script, by theme: [settings.md](settings.md).

### Quality and encoding

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `CJXL_DISTANCE` | `--distance` | `1.0` | Distance of the new files, 0 to 25 (0 is lossless) | overlay |
| `CJXL_EFFORT` | `--effort` | `7` | cjxl effort, 1 to 10: file size and time, not quality | overlay · speed |
| `CJXL_BUFFERING` | `--buffering` | `None` | cjxl buffering (libjxl 0.12 or later): `None` leaves it to cjxl, 0 encodes the whole image, 1 to 3 always stream ([memory](#memory-and---workers)) | overlay · speed |
| `ENCODE_TAG_MODE` | `--encode-tag` | `"history"` | Where a visible copy of the new encode record goes: `"history"` (nowhere else), `"comment"`, `"title"`, `"software"`, `"xmp"` (same as `"history"`) or `"off"` (record nothing) | overlay |
| `KEEP_SMALLER` | `--no-keep-smaller` | `True` | When the re-encode is not smaller, keep a verbatim copy of the source ([Keep-smaller](#keep-smaller-safety-net)) | **safety** |

### Policies for files that cannot gain

Each takes `ask`, `copy`, `skip` or `convert` (`JBRD_POLICY` has no `ask`). Meaning of each, and which wins when several apply: [How it decides](#how-it-decides-what-to-do-with-each-file).

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `ON_DOWNGRADE` | `--on-downgrade` | `"ask"` | The request cannot gain anything: same or lower distance than a lossy source | overlay |
| `ON_REGENERATION` | `--on-regeneration` | `"ask"` | The request would add another lossy generation to a file already at generation 2 or more | **safety** |
| `ON_UNKNOWN` | `--on-unknown` | `"convert"` | The file has no encode record, so nothing can be compared | **safety** |
| `ON_SCAN` | `--on-scan` | `"copy"` | A film scan would be re-encoded lossy (lossless requests and derivatives are never affected) | overlay |
| `SCAN_SCOPE` | `--scan-scope` | `"all"` | Which scans `ON_SCAN` protects: `"all"` or `"raw"` only | overlay |
| `SCANNER_SOFTWARE` | — | SilverFast, VueScan, Epson Scan, Nikon Scan, FlexColor, Frontier, EZ Controller, ScanGear, Plustek | Programs whose Software tag marks a film scan (matched anywhere in the tag, case-insensitive; the same list as the encoder's) | overlay |
| `JBRD_POLICY` | `--jbrd-policy` | `"copy"` | A JXL that holds a JPEG's bit-exact archive (jbrd box): `copy` it, `skip` it or `convert` it (the JPEG recovery is then lost) | **safety** |

### Existing outputs, deleting and checks

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `OVERWRITE` | `--overwrite`, `--sync` | `"smart"` | Existing outputs: `False` skips them, `True` redoes all, `"smart"` redoes those older than their source. `--overwrite` sets `True`, `--sync` sets `"smart"`. In-place modes never skip | **safety** |
| `OVERWRITE_GUARD` | `--no-overwrite-guard` | `True` | Refuse to overwrite an output whose marker names another source; a renamed or moved folder reads that way too. With `--delete-source` the run exits 2 | **safety** |
| `UNDATED_OTHER_SCENE` | `--undated-other-scene` | `"refuse"` | In a run that deletes: an existing output that is not proven to hold its source's photo, where no camera wrote the capture time of both (scans). `"refuse"` keeps both (exit 1), `"replace"` writes over the older one and names it in the log ([the rule](behavior_and_limitations.md#another-photo-of-the-same-name)) | **safety** |
| `EXIFTOOL_IGNORE_MINOR` | `--exiftool-ignore-minor` | `False` | Run ExifTool with `-m` so a JXL whose maker notes it cannot parse is recompressed in the rare case where ExifTool itself must edit its EXIF. Refused with a delete and in place | script |
| `PROVENANCE_CHECK` | `--provenance` | `"path"` | How an existing output is matched to its source: `"path"` (recorded location) or `"content"` (also the bytes: survives moved folders) | **safety** |
| `DELETE_SOURCE` | `--delete-source` | `False` | Delete each source after a verified output; irreversible | **safety** |
| `DELETE_SKIPPED` | `--delete-skipped` | `False` | With `--delete-source`: also delete sources whose output already exists and proves itself. Inert alone (a warning) | **safety** |
| `DELETE_CONFIRM` | `--delete-confirm-off` | `True` | Ask for confirmation before deleting or replacing in place; the flag is for programs that already asked | **safety** |
| `VERIFY_ROUNDTRIP` | — | `True` | Before a delete or an in-place replacement, decode both files and compare the pixels. No flag turns it off | **safety** · speed |
| `VERIFY_LOSSY_MIN_MEAN_RATIO` | — | `0.7` | Lossy pixel check: decoded mean over source mean must stay within this factor in both directions | **safety** |
| `VERIFY_LOSSY_MIN_PSNR` | — | `20.0` | Lossy pixel check: the lowest PSNR, in dB, that still counts as the same picture; a re-encode asks more by its new distance: 32 dB up to distance 0.1, 25 dB up to 0.25, 22 dB up to 0.5 and 20 dB above (never below `VERIFY_LOSSY_MIN_PSNR`) | **safety** |

### Where outputs go

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `CONVERTED_JXL_FOLDER` | — | `"recompressed_jxl"` | Mode 1 (and mode 2 without an output folder): subfolder made inside the input folder | overlay |
| `JXL_FOLDER_NAME` | — | `"JXL_recompressed"` | Modes 3 and 5: the folder made for the recompressed JXLs | overlay |
| `JXL_SUFFIX_TO_REPLACE` | — | `"JXL"` | Mode 4: the word in a folder's name that is replaced | overlay |
| `JXL_SUFFIX_REPLACE` | — | `"JXL_small"` | Mode 4: the word that takes its place (appended as `_JXL_small` when the folder has no such word) | overlay |
| `EXPORT_MARKER` | `--export-marker` | `"_EXPORT"` | Modes 6 and 7: the folder name that anchors them | overlay |
| `EXPORT_JXL_FOLDER` | `--export-jxl-folder` | `"16B_JXL_small"` | Modes 6 and 7: output folder made under the marker | overlay |
| `EXPORT_JXL_SUBFOLDER` | `--export-subfolder` | `""` | Mode 7: only JXLs in this subfolder of the marker folder; empty means all | overlay |

### Colour, derivatives and thumbnails

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `OUTPUT_ICC` | `--output-icc` | `None` | Make a 16-bit colour-converted derivative: `"sRGB"`, `"AdobeRGB"` or the path of an RGB profile. Never in place | script |
| `FAST_COLOR_CONVERSION` | — | `True` | Convert plain matrix and curve profiles in Python instead of with ImageMagick; `False` always uses ImageMagick | overlay · speed |
| `REDERIVE_ON_ENCODE_CHANGE` | `--rederive-on-encode-change`, `--no-rederive-on-encode-change` | `True` | Derivatives: make an existing one again when its recorded distance or effort differs from this run's | overlay |
| `REDERIVE_ON_LOWER_EFFORT` | `--rederive-on-lower-effort`, `--no-rederive-on-lower-effort` | `False` | Derivatives: also make one again when this run's effort is lower at the same distance | overlay |
| `EXPLORER_THUMBNAIL` | `--explorer-thumbnail` | `"auto"` | Small JPEG stored in the JXL for jxl-thumb: `"auto"` (every output when jxl-thumb is installed, lossless outputs otherwise), `"on"` or `"off"` | overlay · speed |
| `EXPLORER_THUMBNAIL_SIZE` | — | `768` | Longest side of that thumbnail, in pixels | overlay |
| `EXPLORER_THUMBNAIL_MAX_SHARE` | — | `0.1` | No thumbnail when it would be more than this share of the file | overlay |

Resize and sharpening have no setting: they are options of a run ([Options](#options)).

### Speed, memory and disks

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `WORKER_MEMORY_FRACTION` | — | `1.0` | Share of the memory budget the parallel encodes may use; 0 turns the cap off ([memory](#memory-and---workers)) | overlay · speed |
| `WORKER_MEMORY_LIMIT` | — | `"both"` | What that budget is: `"both"` (the smaller of commit and free RAM), `"commit"` or `"physical"` | overlay · speed |
| `TEMP_DIR` | — | `None` | Folder for ExifTool argument files and the pixel-check decodes; `None` is the system's. No `%` in its path | overlay · speed |
| `TEMP2_DIR` | `--staging` | `None` | Staging folder (a fast SSD): outputs are written there and moved to their destination | overlay · speed |
| `VERIFY_STAGING_COPY` | — | `True` | Read back and compare a copy out of staging to another drive, in every run; a deleting run always compares | overlay · speed |
| `EXIFTOOL_STAY_OPEN` | — | `True` | Windows: keep ExifTool open and send it each file's commands, instead of starting it for each one | overlay · speed |

### Timeouts

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `CJXL_TIMEOUT` | — | `900` | Seconds allowed for one cjxl, djxl or ImageMagick call | overlay |
| `EXIFTOOL_TIMEOUT` | — | `900` | Seconds allowed for one per-file ExifTool call (the script sets it equal to `CJXL_TIMEOUT`) | overlay |
| `EXIFTOOL_BATCH_STALL` | — | `180` | Planning reads: stop a batch when ExifTool has printed nothing for this many seconds | overlay |
| `EXIFTOOL_BATCH_TIMEOUT` | — | `1800` | Planning reads: stop a batch after this many seconds in all | overlay |

## Options

```
py jxl_recompressor.py <input> [output] [options]
```

`input` is a JXL file or a folder; `output` is a folder, used only by modes 0 and 2 (the other modes say so and ignore it). Options are spelled in full: an abbreviation is refused.

### What to run and how

| Option | Default | What it does |
|---|---|---|
| `--mode 0-8` | `0` | [Output folder mode](#output-modes) |
| `--workers N` | `min(CPU, 16)` | Parallel workers; lowered by the memory cap ([memory](#memory-and---workers)) |
| `--overwrite` | off | Always recompress, even if the output exists |
| `--sync` | off | Recompress only when the source is newer than the output (the setting's default) |
| `--dry-run` | off | Nothing is written, copied, replaced or deleted |
| `--staging DIR` | `TEMP2_DIR` | Staging folder on a fast SSD. A staging folder or `TEMP_DIR` inside the input folder is refused (exit 2) |
| `--clean-staging` | off | Before the run, sweep staging leftovers older than one hour (by their newest date, only names with a `uuid4` prefix, nothing while another run uses the same staging folder). A leftover temp beside an output is removed by a run that writes that output, once it is that old, and only while its JXL is there, of the same kind (a packed JPEG or not): else the leftover may be the photo |
| `--no-preflight` | off | Skip the advisory free-space check; it counts only the files this run writes |
| `--summary-json` | off | One machine-readable `##JXLSUM##` line at the end (the wizard reads it: [automation.md](automation.md#summary-for-programs)) |
| `--version` | off | Print the toolkit version and exit |

### Quality and policies

| Option | Default | What it does |
|---|---|---|
| `--distance 0-25` | `CJXL_DISTANCE` (`1.0`) | Target distance |
| `--effort 1-10` | `CJXL_EFFORT` (`7`) | cjxl effort |
| `--buffering 0-3` | `CJXL_BUFFERING` (`None`) | cjxl buffering level (libjxl 0.12 or later) |
| `--on-downgrade POLICY` | `ask` | `ask`, `copy`, `skip` or `convert` for a request that cannot gain |
| `--on-regeneration POLICY` | `ask` | The same, for a repeated lossy re-encode (generation 2 or more) |
| `--on-unknown POLICY` | `convert` | The same, for a file with no `cjxl d=/e=` record |
| `--on-scan POLICY` | `copy` | The same, for a film scan that would be re-encoded lossy |
| `--scan-scope all\|raw` | `all` | Which film scans `--on-scan` protects |
| `--jbrd-policy POLICY` | `copy` | `copy`, `skip` or `convert` for a JXL that holds a JPEG archive |
| `--no-keep-smaller` | off | Keep the re-encode even when it is not smaller than the source |
| `--encode-tag MODE` | `history` | `history`, `comment`, `title`, `xmp`, `software` or `off`: a visible copy of the new record; the record always goes to `xmpMM:History` unless `off` |

### Derivatives, renaming and thumbnails

| Option | Default | What it does |
|---|---|---|
| `--output-icc TARGET` | `OUTPUT_ICC` (`None`) | `sRGB`, `AdobeRGB` or the path of an RGB `.icc`: a 16-bit colour-converted derivative ([Derivatives](#derivatives-colour-conversion-resize-and-sharpening)) |
| `--resize-long PX` | none | Output long edge in pixels (aspect kept) |
| `--resize-short PX` | none | Output short edge in pixels |
| `--resize-percent P` | none | Output size as a percentage of the source. The three resize options are mutually exclusive |
| `--allow-upscale` | off | Let a resize enlarge an image smaller than the target; recorded in the recipe as `+up` |
| `--sharpen none\|screen\|print` | `none` | Output sharpening after the resize |
| `--sharpen-sigma N`, `--sharpen-gain N`, `--sharpen-threshold N` | the preset's | Overrides of the preset (pixels, gain, 0 to 1). Not in the recipe label |
| `--rederive-on-encode-change`, `--no-rederive-on-encode-change` | `REDERIVE_ON_ENCODE_CHANGE` (`True`) | Derivatives: re-derive when the recorded distance or effort differs, or only when the recipe changes. Ignored, with a warning, on a plain recompression |
| `--rederive-on-lower-effort`, `--no-rederive-on-lower-effort` | `REDERIVE_ON_LOWER_EFFORT` (`False`) | Derivatives: also re-derive when this run's effort is lower at the same distance, or keep the better-encoded file. Ignored, with a warning, on a plain recompression |
| `--keep-folders` | off | Mode 2 with an output folder: each JXL goes into the same subfolder there, not all into one folder. Refused in other modes, with a delete and with an output folder inside the input. [Keeping the subfolders](modes.md#keeping-the-subfolders-in-mode-2) |
| `--rename-from TEXT`, `--rename-to TEXT` | none | [Rename the outputs](#renaming-the-outputs---rename-from----rename-to); `--rename-to` may be empty |
| `--explorer-thumbnail auto\|on\|off\|keep` | `EXPLORER_THUMBNAIL` (`auto`) | Thumbnail stored in the outputs for jxl-thumb. `keep` goes with `--refresh-explorer-thumbnails` only: thumbnails stay as they are |
| `--refresh-explorer-thumbnails` | off | Encode nothing: put the EXIF of existing JXLs, other programs' too, where IrfanView reads it, and write, renew or remove their thumbnails, in place ([below](#explorer-thumbnails-for-existing-files---refresh-explorer-thumbnails)) |

### Folders for modes 6 and 7

| Option | Default | What it does |
|---|---|---|
| `--export-marker NAME` | `EXPORT_MARKER` (`_EXPORT`) | Marker folder name |
| `--export-subfolder NAME` | `EXPORT_JXL_SUBFOLDER` (empty) | Mode 7: only files under `<marker>/<name>` |
| `--link leave LINK PLACE` | none | Modes 6 and 7: leave this link out, so that it no longer ends the run with exit code 1. May be given several times. [Links in the library](modes.md#modes-6-and-7) |
| `--links FILE` | none | The same for many links: a JSON file with the answers |
| `--export-jxl-folder NAME` | `EXPORT_JXL_FOLDER` (`16B_JXL_small`) | Output folder under the marker. One plain folder name that is not the marker and not the input subfolder; modes 6 and 7 only. The configured folder is skipped as a source by later recursive scans |

### Deleting and checking

| Option | Default | What it does |
|---|---|---|
| `--delete-source` | off | Delete each source JXL after its output is verified ([Deleting the originals](#deleting-the-originals)) |
| `--delete-skipped` | off | Also delete sources whose output already existed. Does nothing without `--delete-source` (a warning) |
| `--verify-roundtrip` | off | Decode both sides and compare the pixels of every re-encode of the run, not only of those that delete or replace in place |
| `--delete-confirm-off` | off | Skip the interactive confirmation (the wizard asks its own and passes this) |
| `--provenance path\|content` | `path` | How an existing output is matched to its source |
| `--no-overwrite-guard` | off | Overwrite an existing output whose marker names a different source, with a log line per file. Refused with `--delete-source` (exit 2) |
| `--undated-other-scene {refuse,replace}` | `refuse` | Only with `--delete-source`, and only where no camera wrote the capture time of both the file and the existing output (scans): one that is not [proven to hold the same photo](behavior_and_limitations.md#what-proves-that-an-output-is-this-photos) is refused (both files stay, exit 1) or written over and named in the log. Two different capture times are never replaced so |
| `--exiftool-ignore-minor` | off | Run ExifTool with `-m`. Needed only when ExifTool itself must edit the EXIF (the log says `EXIF edited by ExifTool after the block`: an EXIF block that would no longer fit a JPEG once edited, or that cannot be edited in place) and the maker notes are of a kind it cannot parse; the note is then carried over as it is, unchecked (`METADATA WRITTEN UNCHECKED (-m)`). By default such a file is an error and no output is written. Refused with `--delete-source` and in place (exit 2) |

## Output modes

Same nine modes as the other scripts; the full description, with a folder tree for each, is [modes.md](modes.md#the-modes-at-a-glance), and the folder names of this script are in [its table](modes.md#folder-names-per-script).

| Mode | What it does |
|---|---|
| 0 | Flat: a file, or the files of a folder (not its subfolders). **Without an output, or with the source's own folder as output** (what a manifest row sends; also under another name: a junction, a subst drive, a UNC share) the source is **replaced in place**, with a confirmation |
| 1 | Flat folder → `recompressed_jxl/` inside it (`CONVERTED_JXL_FOLDER`) |
| 2 | Recursive → one flat output folder (default: `<input>/recompressed_jxl`) |
| 3 | Recursive → `JXL_recompressed/` inside each source folder (`JXL_FOLDER_NAME`) |
| 4 | Recursive → a sibling folder with the token replaced (`16B_JXL` → `16B_JXL_small`; `_JXL_small` appended when there is no token) |
| 5 | Recursive → a sibling `JXL_recompressed/` next to each source folder |
| 6 | Capture One `_EXPORT` workflow: files under a marker folder → `<marker>/16B_JXL_small/` (`--export-jxl-folder`) |
| 7 | Mode 6 restricted to one export subfolder (`--export-subfolder`) |
| 8 | Recursive **in place**: each JXL is replaced next to itself, with a confirmation |

Which `_EXPORT` counts, how modes 6 and 7 drop the first folder below the marker, and what a single file as input does: [modes.md](modes.md#modes-6-and-7).

### What a recursive scan leaves out

- **This script's own output folders**, below the input folder: `recompressed_jxl`, `JXL_recompressed`, `16B_JXL_small`, `JXL_small`, and the folder set by `EXPORT_JXL_FOLDER` or `--export-jxl-folder` (for example a derivative folder such as `16B_JXL_sRGB`). A re-run never eats its own output. Pointing the input **at** such a folder to compress it again works: only descendants are filtered.
- **Other tools' output folders**, in modes 6 and 7: the transcoder's JPEG archives (`JXL_jpeg` and its configured folders, read from its settings), which share the masters' names. A folder the encoder writes masters into is never skipped, nor one mode 7 asks for ([modes.md](modes.md#leaving-folders-out)).
- **Derivatives**, in mode 6 and in mode 7 without an explicit subfolder: a file carrying `jxlphoto-derived` sits next to its master with the same name and would land on the same output. A file whose marker cannot be read is kept. To process a derivative folder on purpose, use mode 7 with that folder as the subfolder.

### Output inside the input, and two sources on one output

- **Mode 2 with an output equal to the input is refused** (exit 2). Mode 2 is recursive and writes flat by name: root files would be replaced in place while files from subfolders were flattened into the root, mixed with the originals. Use mode 0 or 8 for a true in-place run. Mode 0 accepts its own folder as output: it is flat, so that is the in-place run.
- **Modes 1, 3, 4, 5, 6 and 7 compute their own folders** and ignore the output positional (a warning).
- **An output folder inside the input tree is scanned too.** ([`--keep-folders`](modes.md#keeping-the-subfolders-in-mode-2) refuses one.) A run where one file's output would be another file this run takes as a source, even one the policy skips, stops before writing anything: exit 2, `Output would overwrite another source of this run`. Two sources on one output stop the run the same way.
- **A second run over the same folders works when the marks prove it.** A file in the inner folder whose `jxlphoto-src` (with `--provenance content`, `jxlphoto-srcsum`) is the master's, and whose encode record is the master's record plus a later encode (or the same record and the same `srcsum`: a verbatim copy), is that master's output and is not taken as a source; an INFO line counts them. The marks are read only when such a pair exists. It is all or nothing: with one file the marks do not prove (no marks, marks that cannot be read, another master's record, a master re-made at another distance or effort, an output made with `--encode-tag off`), no file is taken out, the run is judged as before and the log names each such file and why. A derivative in that layout still ends with exit 2 from the second run on (it carries no `jxlphoto-src`); `--no-overwrite-guard` changes nothing here. The simplest layout is an output folder outside the input, or one named like the script's own.
- **`--rename-from` and `--rename-to`** rename the output at planning time ([below](#renaming-the-outputs---rename-from----rename-to)).

### Overwriting an output that is not this file's

- **A foreign output is refused, in every mode.** A run that would re-encode over an existing output whose `jxlphoto-src` / `jxlphoto-srcsum` markers name a **different** origin refuses it (`REFUSED | ... different origin`, exit 1, listed in the failures; `--dry-run` previews it), with or without `--delete-source`. That output may be the only copy of another photo. `--overwrite` does not override the refusal: rename one of the files or write into another folder (moved sources: `--provenance content`). A markerless output is overwritten; one whose markers cannot be read is refused, because it may be another photo's archive. [Renamed folders and the overwrite guard](behavior_and_limitations.md#renamed-folders-and-the-overwrite-guard) explains the guard and `--no-overwrite-guard`.
- **What is only skipped is asked too:** an up-to-date output that was made from another file than this JXL, by both records, is compared with it; another photo is refused and named, exit 1 ([whose file is that](behavior_and_limitations.md#whose-file-is-that-before-a-photo-is-skipped)). Not in a run that makes derivatives: they name no master.
- **A lossless JPEG archive (jbrd) never carries markers**, so it has its own rule: an existing jbrd output is overwritten only by the same bytes, or by an archive that `djxl --reconstruct_jpeg` turns into the same JPEG (that photo archived again at another effort). Anything else is refused, with `--no-overwrite-guard` too: the verbatim copy may be the only one left once `--delete-source` removed its source.

## How it decides what to do with each file

Every JXL written by this toolkit records its encoding parameters as an append-only lineage chain (`gen=N | cjxl d=X e=Y | cjxl d=... e=...`), in the `xmpMM:History` entry of the file ([the record](metadata_written.md#the-encode-record)). The recompressor reads the History first, then `XMP-dc:Description` and the EXIF Software field, where older files and `--encode-tag` copies keep it. `gen=N` is the number of **lossy** generations the file has been through (a `d=0` entry is recorded and does not count). It compares the record with the request:

| Situation | Category | Default action |
|---|---|---|
| Source lossless (`d=0`), request lossy | **ok**: first lossy generation, the best possible quality at that distance | recompress |
| Source lossless, request lossless with **higher** effort | **ok**: same pixels, smaller file | recompress |
| Source lossy at `d_old`, request `d_new > d_old` | **ok**: a genuinely smaller target | recompress |
| Request `d_new == d_old` (any effort) | **downgrade**: buys nothing but a generation of loss | `ask` |
| Request `d_new < d_old` | **downgrade**: quality cannot be recovered; the file only grows | `ask` |
| Lossless → lossless with effort at or below the recorded one | **downgrade**: same pixels, no gain | `ask` |
| No `cjxl d=/e=` record found | **unknown** | `convert` |
| **Generation 2 or more, and the request is lossy** | **regeneration**: a REPEATED lossy re-encode | `ask` |
| **A film scan, and the request is lossy** | **film scan** ([below](#film-scans-are-not-re-encoded-lossy---on-scan)) | `copy` |

Each policy accepts:

- **ask**: one batch prompt before the run. Interactive only; an unattended run (no terminal, a scheduler, the wizard) treats it as *skip*: it fails closed.
- **copy**: copy the original JXL **verbatim** (zero generation loss).
- **skip**: leave the file out of the run.
- **convert**: re-encode anyway.

When several rules apply to one file, the more conservative action wins (skip, then copy, then ask, then convert). The rules are independent: the regeneration and film-scan rows fire *in addition* to the others.

### Regeneration: why generation 2, not 1

The threshold is generation 2, not 1: every lossy JXL this toolkit's own encoder produces is born at `gen=1`, so guarding at 1 would turn the recompressor's main use, taking the encoder's `d=0.1` masters to a final `d=1.0` archive, into an `ask` that silently skips everything on unattended runs. The first recompression of an encoder output is expected; the guard exists for the **second** lossy re-encode onwards. Measured on real files, each extra lossy generation costs about 0.2 to 0.6 dB of PSNR on top of what the byte reduction alone costs, and the recorded nominal `d` stops describing the result: a 19-generation chain of small steps landed 9 dB below a single direct encode at the same file size. The `d_new > d_old` test compares one step at a time and cannot see that; the `gen=` count can. A lossless request does not fire the guard: a lossless step adds no loss.

The `gen=` count only covers the encodes this toolkit recorded, so two things count as **one hidden generation** each, on top of it. The stored `gen=` never changes; the hidden generation exists only for this decision.

- **A first master that already came out of a lossy step:** origin `jpeg` (a JPEG master), `jxl-lossy` (a third-party JXL that `jxlinfo` read as lossy) or plain `jxl` (unknown, treated as lossy: the side that only asks) meets the guard at `gen=1`, as if it were `gen=2`. `tiff8`, `tiff16`, `png8`, `png16`, `png` and `jxl-lossless` are unaffected ([where the first master came from](README_jxl_tiff_encoder.md#where-the-first-master-came-from-jxlphoto-origin)).
- **A lossy JXL the transcoder wrote without an encode record**, which is every one written by v2.31.0 or older: its History entry names the transcoder, it carries `jxlphoto-src`, and nothing records its distance. It counts as one more hidden generation, of unknown distance, and the record the recompression writes starts above it (`gen=2`, never `gen=1`).

The record is kept as a chain. Each re-encode **appends** its `cjxl d=/e=` entry and keeps the old ones; `gen` is recounted on every write as `max(stored gen, number of lossy entries)`, never incremented, so a hand-edited field corrects itself on the next pass. Repeated entries are real history (`cjxl d=0.1 e=7 | cjxl d=0.1 e=7` is two generations) and are never collapsed. When a file carries the record in another field than the one this run writes, the chain is **migrated**, never dropped, and the count is read over both fields; user text in the field (a caption) stays first. `--encode-tag off` strips the record and writes `no encode record` in the History: it is the only way to discard the lineage on purpose.

### Film scans are not re-encoded lossy (`--on-scan`)

A film scan is never re-encoded **lossy** unless you ask: by default it is copied verbatim (`ON_SCAN` = `"copy"`), whatever its current distance. A scan can only be redone by scanning again, a "final" scan is often the only copy left, and the heavy processing a raw negative gets later (inversion, curves) magnifies a loss that is invisible in the file. A lossless request is never affected, and neither are derivatives (colour conversion, resize, sharpening): they never replace the master.

A JXL counts as a film scan when:

- the encoder marked it (`jxlphoto-scan:raw` or `jxlphoto-scan:final`);
- it is the IR page of a split scan (`jxlphoto-subfiletype:4`);
- its Software tag names a program in `SCANNER_SOFTWARE`;
- or it was made from a TIFF (`jxlphoto-origin:tiff8` or `tiff16`) that had neither a Software tag nor camera EXIF (lab scans, Epson Scan).

The last three cover masters archived before the marker existed. A master marked `jxlphoto-scan:no` (the encoder took its tagless TIFF for a camera's, by its 160×120 thumbnail page) is never a scan. `--scan-scope raw` protects raw scans only and lets final ones be recompressed; a scan without the marker then counts as raw.

### Planning takes a while on a hard disk

All of this is decided **before** the first file is converted. The run reads each source's record with ExifTool, walks its boxes for a `jbrd`, and checks the existing outputs. Every file is opened at least twice. On a hard disk that costs roughly 0.15 to 0.25 s per file: a folder of 3 327 JXLs once planned for 13 minutes before the first `[1/N]` line. The log says so as it starts, counts the records while it reads them with an estimate of the time left (quiet when they come fast, then at a growing interval), and its last planning line says where the time went. At the rate measured on a 20 TB SATA hard disk:

```text
Planning 1355 file(s): reading each one's encode record and checking for a jbrd box — on a hard disk this can take several minutes...
  Encode records: 100/1355 read (18s, ~4m left)
  Encode records: 400/1355 read (1m10s, ~3m left)
  Encode records: 1200/1355 read (3m31s, ~27s left)
Planned in 3m58s (up-to-date check 0s, encode records 3m58s, jbrd check 0s, output checks 0s)
```

Practically all of it is the ExifTool read of each file's record; the `jbrd` walk that follows finds the same files already in the system's cache.

**A sync plans only what it will process.** A file whose output already exists and is newer than the source is skipped whatever its record says, so it is set aside first, from the two files' dates alone, and never read:

```text
1290 file(s) already up to date at the destination: skipped without reading them
Planning 65 file(s): reading each one's encode record and checking for a jbrd box — ...
```

A derivative run still reads the existing derivatives' `jxlphoto-derived` label (one ExifTool read per output) to see whether the recipe or the distance and effort changed; only its own derivatives with nothing to re-derive are set aside. Runs that delete (`--delete-source`), `--overwrite` runs and in-place runs plan every file.

A record the planning read could not get (ExifTool failed or stalled on the file, or could not parse its XMP) is "cannot tell", never "no record": the file is left as it is and counted as an error, and the next run tries again.

### JXLs transcoded from JPEG (jbrd box)

A JXL produced by `jxl_jpeg_transcoder.py` carries a **jbrd box**: the original JPEG is bit-exact recoverable from it (`djxl --reconstruct_jpeg`), and `checksums.md5` binds those bytes for the transcoder's delete gates. Recompressing destroys both, so these files are **copied** verbatim by default, whatever distance you asked for. `--jbrd-policy convert` overrides this, logged per file, because the JPEG recovery is gone for good. A jbrd box that cannot be read is "cannot tell": the file is left as it is and counted as an error.

When the JXL was made from a rotated JPEG its codestream carries the orientation, and a re-encode applies it to the pixels. The output's EXIF Orientation is then set to 1 (and XMP `tiff:Orientation` removed) so a viewer does not turn the picture a second time, and the JPEG's own value is recorded once as `jxlphoto-orientation:<n>` in `dc:Relation`; the transcoder reads it to give a JPEG its original orientation back ([details](README_jxl_jpeg_transcoder.md)). The orientation is read with `jxlinfo` (it ships with libjxl) or, without it, from the JXL's header. A verbatim copy is untouched.

### Profiles with no native JPEG XL form (scanner profiles, table curves)

JPEG XL describes most working spaces natively (sRGB, Adobe RGB, ProPhoto, gamma curves). A profile it cannot describe, such as tone curves stored as tables or a scanner's LUT profile, survives only as an embedded "ICC blob", and a **lossy** file carrying one decodes as LINEAR sRGB. Converting back into the profile is only approximate, and for an input profile with A2B tables and no B2A (scanner profiles) it is plainly wrong. So, like the encoder's default:

- A source whose profile has no native form is decoded in its own space and re-encoded **tagged sRGB with the real profile in XMP** (the `jxlphoto-iccprofile` item; the encoder's "skip"). The toolkit's decoder assigns it back; other viewers show the numbers as sRGB. The same applies to the final encode of a derivative. Whether a profile has a native form is probed on a 16×16 image and cached per profile for the run.
- A source that already IS a lossy ICC blob is **never re-encoded**: it is copied verbatim (`COPY (lossy ICC blob)`; in place it is left as it is). With a libjxl before 0.12 it is that file's error, and the source stays ([the message](messages.md#a-file-was-refused)).
- A profile with A2B tables and no B2A is never a conversion **target**: a "keep" derivative (resize or sharpen without `--output-icc`) of a lossy-blob file with such a profile is refused, and so is `--output-icc` naming one.

`jxlinfo` skips the extra decode for files whose colour space is native; without it every file takes the careful route. Why the original profile travels in the XMP: [design_notes.md](design_notes.md#the-original-icc-travels-in-the-xmp).

### Keep-smaller safety net

After every re-encode the sizes are compared. If the new file is **not smaller** than the source (already well-compressed content, a very high effort request), the output is replaced by a verbatim copy of the source: same bytes, zero generation loss. The copy is proven by size and MD5 against its source, and a copy that fails is an error of that file, never counted as done. In in-place runs the original is simply kept. A multi-page group held by it says so ([in place](#deleting-the-originals)). `--no-keep-smaller` turns it off; a derivative run always has it off.

## Metadata

cjxl cannot be trusted to carry metadata across a JXL → JXL re-encode, so the script copies it explicitly: the source's EXIF block as stored (every tag with its type, count and bytes, the byte order kept; nothing rewritten or added), XMP and IPTC with ExifTool, **appends** the new `cjxl d=/e=` entry to the lineage chain, and keeps the provenance markers (`jxlphoto-src:`, `jxlphoto-srcsum:`, the multi-page `jxlphoto-mpg:` and the rest) verbatim: an archive made by `jxl_tiff_encoder.py` stays provable as it is. Each re-encode also appends one `xmpMM:History` entry naming this toolkit's version (`derived` for a derivative); verbatim copies gain none, since their bytes are the source's ([Processing history](metadata_written.md#processing-history-xmpmmhistory)). Every field and token this script writes is listed in [metadata_written.md](metadata_written.md).

- **The EXIF as stored.** cjxl's own copy is taken out of the new file and the source's Exif box goes in as it is, the last metadata write. The run's own EXIF edits (the orientation reset of a JXL made from a JPEG, a derivative's sizes, `--encode-tag software`) are made in that block first, each value where it was, the maker note untouched; otherwise the block is byte for byte the source's. A source whose Exif box cannot be read is an error, never a file without EXIF. Only when the block cannot be edited that way (it would no longer fit a JPEG) does ExifTool make the edits, and a maker note it cannot parse then makes the file an error ([`--exiftool-ignore-minor`](#deleting-and-checking)).
- **Plain boxes, before the codestream.** `Exif` and `xml ` are written as plain boxes placed before the codestream, the layout the encoder produces; cjxl would otherwise leave them Brotli-compressed between the codestream parts, which IrfanView cannot read ([viewers](messages.md#viewers)).
- **The source's other boxes come back**, byte for byte: cjxl rewrites the file and keeps only Exif and XMP, so another program's box would be gone without a word. Left out, each with a WARNING naming it: the boxes that describe the OLD codestream: `jbrd` (rebuilds the original JPEG from it), `jhgm` (an HDR gain map), `jumb` (JUMBF/C2PA: its signature covers the old file) and `jxli` (a frame index). cjxl copies a JXL's `jumb` and `jhgm` into its output by itself; those copies are removed, so the new file holds neither. A derivative takes no other box, with the same WARNING per box.
- **An animated JXL is refused as a derivative** (an ERROR, no output): every step of the recipe reads the first frame only.
- **The origin.** A re-encode or conversion of a source with **no** `jxlphoto-origin` records where its first master came from: `jxl-lossy` or `jxl-lossless` for a JXL no script of this toolkit wrote (what `jxlinfo` reads in its header: XYB means lossy; no XYB means the last encode was lossless), plain `jxl` when `jxlinfo` cannot tell, and `jpeg` when a `jbrd` container is converted. An origin the source does carry is kept, derivatives included. A source with other `jxlphoto-*` markers but no origin stays unknown, never guessed.

### Explorer thumbnails

A re-encoded output never inherits the source's thumbnail box (it would show the source's pixels). With `EXPLORER_THUMBNAIL` or `--explorer-thumbnail` a fresh one is made from the output: by default (`auto`) for every output when jxl-thumb is installed, and for lossless outputs (`--distance 0`) only otherwise; `on` is every output, `off` none. It needs `djxl` and ImageMagick; without them the output is written without one. It is added after the keep-smaller decision, so its size never decides whether a re-encode is kept, and a verbatim copy keeps the source's, which is still valid. What the thumbnail is and why lossless files need it: [the encoder's page](README_jxl_tiff_encoder.md).

### Explorer thumbnails for existing files (`--refresh-explorer-thumbnails`)

```powershell
py jxl_recompressor.py "D:\Photos" --mode 8 --refresh-explorer-thumbnails --explorer-thumbnail keep
py jxl_recompressor.py "D:\Photos" --mode 8 --refresh-explorer-thumbnails
py jxl_recompressor.py "D:\Photos" --mode 8 --refresh-explorer-thumbnails --explorer-thumbnail on
py jxl_recompressor.py "D:\Photos" --mode 8 --refresh-explorer-thumbnails --explorer-thumbnail off
```

Encodes nothing. It takes the JXLs the given `--mode` would take as sources (mode 0: the folder; 8: with subfolders; 6 and 7: inside the export marker) and, per `EXPLORER_THUMBNAIL`, stores the thumbnail of each one that has none, renews a stale one (its fingerprint names other image data), leaves a current one alone, or, with `off`, removes them. With `keep` it leaves every thumbnail as it is and only looks after the EXIF. `auto` covers every file when jxl-thumb is installed, and otherwise asks `jxlinfo` which files are lossless. A small file is skipped: an image no larger than `EXPLORER_THUMBNAIL_SIZE`, or a thumbnail that would be more than `EXPLORER_THUMBNAIL_MAX_SHARE` of the file.

- **The dry run** (`--dry-run`) lists what would change and edits nothing. A file it would give a thumbnail shows `WOULD TRY`, not "written": the real run can still find that file too small and skip it.
- **The EXIF goes where IrfanView reads it**, whatever `EXPLORER_THUMBNAIL` says. JXLs of cjxl, ffmpeg, ImageMagick and ExifTool, and those v2.17.0 to v2.19.0 wrote, hold their camera data where IrfanView shows none of it: compressed, too far behind in the file, or with an offset. The refresh writes the same EXIF block, plain, at the front. A file where only that changed is logged `REORDERED`; one IrfanView already shows is not touched. A thumbnail never pushes an EXIF out of IrfanView's reach (until v3.0.0-beta1 it did in files cjxl made with plain metadata boxes; a run with `keep` puts them right).

| The EXIF before | After |
|---|---|
| shown by IrfanView | not touched (with a new thumbnail: at the front) |
| compressed, too far behind, or with an offset | plain, at the front, the same bytes |
| damaged, more than one, or with bytes beside it that nobody knows | left as it is, and the log says why |
| none | none: the program that made the file put none in |
| in a file with a JUMBF box, which may be a C2PA signature | left as it is, and no thumbnail either: any change would break the signature |

- **A thumbnail goes back before the image data**, its documented place, when a restamp or an adopt stamp had moved it to the end. jxl-thumb reads every box, so Explorer kept showing it; the box is moved back, bytes unchanged, and logged `REORDERED`.
- **How a file is edited.** Through a copy beside it. Before the copy replaces the file, the **whole codestream** (SHA-256), every other box and the EXIF block are compared byte for byte, and the integrity check runs; then the copy is flushed to the disk. The file then gets its **own modified date back**: the encoder's sync compares that date with the TIFF's, so a TIFF re-exported since still reads as newer and is reconverted on the next sync. When only the place of the EXIF changed, the size is the same too: a backup that goes by size and date does not copy the file again, and its older copy holds the same photo and the same data. photo-backup does see it, and takes it for a changed photo without a new date: it asks about each of these files, `always` does not cover them, and a run at night ends with exit code 1 until you have answered. So mend a library in one go, and make the backup yourself afterwards.
- **What is made from a file still knows it.** A TIFF decoded from it before the mend stays "decoded from this JXL and not changed" for the encoder's sync, and an exported JPEG still never replaces it. A delete of the JXL is more careful: a TIFF that names the file's older bytes no longer proves it, so `--delete-source` keeps the JXL until you decode again.
- **What stays with the file:** its date, the day it was made, and hidden. Not its other streams, such as the mark Windows puts on a download. A file that changed meanwhile, is read-only or is open in another program is left untouched (an error). A bare codestream file (no container) is wrapped in one first; the image data is unchanged.
- **Never edited:** a JPEG → JXL lossless file (`jbrd`; menu 7 or `--repair-jbrd` puts its EXIF in order), and a file whose `jbrd` box cannot be read (an error), and one that waits in the cloud (OneDrive's "available online"): looking at it would download it.
- **Cannot be combined** with an output folder, `--delete-source`, `--output-icc`, the resize options or `--sharpen` (exit 2). It needs `djxl` and ImageMagick; with `keep` or `off`, neither.

Menu 6 of `jxl_photo.py` runs it ([Maintenance menus](README_jxl_tools.md#maintenance-menus)).

## Deleting the originals

What each conversion proves before it deletes, in all four scripts, is in [guide_delete_safely.md](guide_delete_safely.md#what-each-conversion-proves-before-it-deletes). The rules of this script:

`--delete-source` removes each source JXL after its output is:

1. **written and verified at its final path** (the container box chain is walked; a bare codestream, which no output of this toolkit is, fails it);
2. **for a verbatim copy, matched by size and MD5** against its source (a policy copy, a keep-smaller copy, a lossy ICC blob);
3. **matched to its source by provenance** (`jxlphoto-src:` / `jxlphoto-srcsum:`, per `--provenance`) in the modes that collapse folders; and
4. **for a re-encode, decoded and compared with its source pixel by pixel**: pixel-exact for lossless → lossless, brightness and PSNR floors when a lossy step is involved (`VERIFY_LOSSY_MIN_MEAN_RATIO`, `VERIFY_LOSSY_MIN_PSNR`).

A source is **kept**, never deleted, when:

- it changed on disk since this run read it, or its output changed since this run wrote it. Both are checked when the gate judges the file and asked again right before the delete; for a multi-page document every page is checked again before the first is deleted;
- its marks could not be read, so its re-encode carries no `jxlphoto-origin` that only this file could give it;
- its re-encode leaves metadata out that the script does not declare: `REPLACE HELD, source kept` (in place) or `its output leaves metadata out`, and `GROUP HELD IN PLACE` for a multi-page group. The WARNING `>Metadata left out | <file> | ...` names what; the end of the run counts them (`metadata_left_out`, `metadata_unexpected` in `--summary-json`);
- the source's picture data does not match its `jxlphoto-codesum` record (an error: nothing is re-encoded, replaced or deleted, and the Explorer thumbnail refresh skips it);
- or the gate cannot tell for another reason: an unverifiable output blocks the deletion, it is never waved through. A check that raises keeps its own source only; after a Ctrl+C no new check starts and nothing is deleted.

The pixel check (check 4) is `VERIFY_ROUNDTRIP`. It runs in every run that deletes its sources and for every file replaced in place; a re-encode that does not compare is an error, and its source stays. A plain copy to another folder without a delete is not checked, and a derivative never is (it is not a copy). `--verify-roundtrip` checks every re-encode of the run. A run that checks needs `djxl`, `numpy` and `imagecodecs`: without them it stops before any file (exit 2 when a delete or an in-place replacement asks for it, exit 1 for `--verify-roundtrip`). The check of an output that was already there (`--delete-skipped`) runs in the gate, in parallel (the run's worker count, capped by memory): ten 45 MP masters already recompressed take 12.4 s instead of 20.3 s with 16 workers. What the checks cost and what turning one off risks: [speed_and_checks.md](speed_and_checks.md#checks-the-settings-file-cannot-turn-off).

**`--delete-skipped`** widens the deletion to sources whose output already existed (finishing an interrupted archive). The existing output must pass every gate, and for a skipped **re-encode** that includes the provenance proof, in **every** mode: its `jxlphoto-src` / `jxlphoto-srcsum` markers must match the source's, the `srcsum` included, so the output of an older master is never the proof for a master rebuilt since from a changed TIFF (`KEEP (existing output was made from an EARLIER version of this master ...)`: re-run with `--overwrite`). A missing or unreadable marker fails **closed** and the source is kept. The recompressor copies the markers verbatim from the source, so a genuine previous re-encode passes. A skipped **copy** is proven by its MD5. Armed without `--delete-source` it does nothing, with a warning.

**If the group markers of the run cannot be read** (an ExifTool failure), nothing is deleted and the run ends with exit 1.

**Multi-page documents** delete as a **group**: every page sharing a `jxlphoto-mpg:` id in the same folder must pass its own gates, or no page of the group is deleted. A page that did not make it this run at all (its conversion failed, a policy skipped it, provenance refused it) counts as a failed page and keeps its siblings. So does a page that is not in the run: each page records how many the split produced (`jxlphoto-pages:`), and a group with fewer pages in the run than that (a single file as input, a sibling left out) is kept whole. A group's deletes run with Ctrl+C held: a press waits until the group is done.

### In place

In-place runs (mode 0 without an output folder, and mode 8) replace the source only after the re-encode passed every gate, its pixel check included:

- **Through a temp file in the destination folder** and an atomic `os.replace` on the same volume; a cross-volume move never lands on the only copy. A copy out of staging is first compared with the staged file (size, MD5, integrity).
- **The source must still be the file the run read.** One rewritten by another program during its re-encode is not replaced (`REPLACE REFUSED, source kept`, counted as an error); the next run re-encodes the new version.
- **A multi-page document is replaced all or nothing.** The pages of one `jxlphoto-mpg:` id are swapped only after every page of the group has settled, and a page that failed, one rewritten during the run, one whose siblings did not all take part, or one whose marks were not read vetoes the whole group (`GROUP HELD IN PLACE`, the re-encodes discarded). The swap itself: each original is set aside under a second name, `<name>.<id>.jxlphoto-swap`, which is a hard link, so the page's own name never goes missing (a rename where the volume has no hard links); the re-encodes take the pages' names; any failure puts every original back. Ctrl+C is held until the group is done. A run killed in the middle leaves a second name; the next run removes it when it is a second name of the same file, and names any other leftover.
- **When group markers cannot be read** for some files (an ExifTool failure, an XMP it cannot parse), those files are not replaced, and neither is any page of a multi-page group in their folders whose declared page count (`jxlphoto-pages`) is not the number of its pages read. Each is an error, left as it is; the line names the files, and the next run tries again. A file of that folder read without a group marker, and a group whose pages are all there and read, are replaced. A read that names no file holds every in-place file.
- **A page whose re-encode is no smaller** (keep-smaller) holds its group the same way, and the line says so. Such a group is re-encoded, and held, on every run; `--no-keep-smaller` replaces it whole.

### The confirmation

A run that deletes (`--delete-source`) or replaces in place asks once before it starts, and only when its plan would actually write into a source or hand one to the gate: a lossy run asks you to type the current time (`HHMM`), a lossless run to type `yes`. Anything else, or no terminal, cancels: exit 3, nothing deleted. `--delete-confirm-off` skips the question; the wizard asks its own ([guide_delete_safely.md](guide_delete_safely.md#the-confirmation)).

## Derivatives: colour conversion, resize and sharpening

A **derivative** is any run that shapes output pixels instead of plainly recompressing the master: `--output-icc` (colour conversion), `--resize-long`, `--resize-short` or `--resize-percent` (Lanczos resize) and `--sharpen` (output sharpening). The recipes combine, and every guarantee below applies to all of them. The task guide, with recipes, is [guide_copies.md](guide_copies.md). The transcoder's JXL → JPEG and PNG copies follow the same resize and sharpening rules ([README_jxl_jpeg_transcoder.md](README_jxl_jpeg_transcoder.md)).

### What a derivative never does

- **Never in place.** Modes 8 and 0 without an output are refused (exit 2): the converted file would replace the master. Pick a mode that writes to another folder (1 to 7).
- **Never deletes.** `--delete-source` with a derivative is refused (exit 2), and so is `--verify-roundtrip` (it compares against the source, which a derivative no longer matches).
- **Never overwrites what is not its own derivative**, even with `--overwrite`: an existing file at the destination without a `jxlphoto-derived:` token (or whose markers cannot be read) is REFUSED, so pointing `--export-jxl-folder` at the master folder cannot destroy the masters.
- **Never proves an archive.** `jxlphoto-src` and `jxlphoto-srcsum` are dropped (a derivative must never prove that the original TIFF is archived: the encoder would otherwise accept it under `--delete-skipped`), and the `jxlphoto-iccprofile` copy is replaced by the target profile, so decoding the derivative to TIFF labels it with the colour space its pixels are really in.
- **Never a verbatim copy.** The `copy` policies (downgrade, regeneration, jbrd, scan) become **skip**, and keep-smaller is off: a copy would carry the source colour space into a folder that promises the target's.
- **Never a thumbnail or an IR page.** A derivative is made of the photo, not of the **thumbnail page** a split TIFF carried (`<name>_page1_thumbnail.jxl`, marked `jxlphoto-thumb`), nor of the 160 px thumbnail a camera or its software writes into its own TIFF without flagging it (a page other than the first, at most 160 px on its long side), nor of a scanner's **infrared (mask) page** (`jxlphoto-subfiletype:4`). Those are skipped and counted in one line. A plain recompression still includes them, so a split stays complete. A scanner's IR channel (a fourth channel that is not alpha) is dropped before the conversion.
- **Never an animation.** A derivative of an animated JXL is refused.

### Colour conversion (`--output-icc`)

`--output-icc sRGB|AdobeRGB|<path to .icc>` converts the master: it is decoded at 16 bits, converted from its own profile (fixed **relative colorimetric with black point compensation**) and re-encoded at the requested `--distance`, still **16 bits** (8-bit lossy JXL was measured to be no smaller, so there is no 8-bit option). Plain matrix and shaper profiles (a 3×3 matrix with gamma or sRGB-form curves: sRGB, Adobe RGB, ProPhoto and the other working spaces) are converted in Python, without a temporary PNG (`FAST_COLOR_CONVERSION`); any other profile, a resize or a sharpening goes through ImageMagick. The run logs how many files took each route. Use it to make light delivery copies from the masters, for example a file of a few MB to replace a JPEG:

```powershell
# The master, as usual: 16-bit TIFFs under an _EXPORT folder become 16B_JXL masters
py jxl_tiff_encoder.py "D:\Photos\2025" --mode 7 --export-subfolder TIFF16 --distance 0.05

# A light 16-bit sRGB derivative, with the profile swapped in the name
py jxl_recompressor.py "D:\Photos\2025" --mode 7 --export-subfolder 16B_JXL `
     --export-jxl-folder 16B_JXL_sRGB --output-icc sRGB --distance 1.0 --sync `
     --rename-from ProPhoto --rename-to sRGB

# A light JXL derivative, 4000 px on the long edge, with screen sharpening
py jxl_recompressor.py "D:\Photos\2025" --mode 7 --export-subfolder 16B_JXL `
     --export-jxl-folder 16B_JXL_4k --output-icc sRGB --resize-long 4000 `
     --sharpen screen --distance 1.0
```

| Target | What it is |
|---|---|
| `sRGB` | The built-in sRGB (Pillow, littleCMS); needs Pillow |
| `AdobeRGB` (also `adobe`, `adobergb1998`) | The built-in Adobe RGB (1998)-compatible matrix and curve profile: 0 difference from Adobe's own profile in 8 bits at intents 0 and 1 (measured) |
| any path to `.icc` or `.icm` | A real **RGB** profile. CMYK and grey profiles are refused before the batch starts, and so is an input or scanner profile with A2B tables and no B2A: nothing can be converted into it faithfully |

A grey master is never colour-converted (an RGB profile on one channel is invalid); it is still resized and sharpened, and its label says `grey`.

The derivative is built **from the master JXL**, not from the TIFF: on a 16 MP ProPhoto photo, master `d=0.05` → sRGB `d=1.0` measured 38.086 dB against a direct encode of the TIFF at 38.102 dB, at the same size ([why](design_notes.md#copies-are-made-from-the-master)). "Keep the original colour space" is simply not passing `--output-icc`.

### Resize and sharpening

`--resize-long PX`, `--resize-short PX` and `--resize-percent P` (mutually exclusive) write the derivative at another size; the aspect ratio is always kept. Without `--allow-upscale` an image already smaller than the target is **never enlarged**: it keeps its size and the run logs `Already smaller than the target — kept at W×H`. `--resize-percent` above 100 is an error without the flag, and when an upscale is allowed the label records it (`+up`). The Lanczos resize runs in the image's own gamma-encoded space (the ImageMagick default), not in linear light.

`--sharpen none|screen|print` (default: `none`) applies output sharpening after the resize. Colour images are sharpened on the Lab **L** channel only (no colour fringes); a grey image is sharpened directly. The preset numbers live in one table (`SHARPEN_PRESETS`), in **output pixels** so one preset works at any size:

| Preset | sigma (px) | gain | threshold |
|---|---|---|---|
| `screen` | 0.80 | 0.60 | 0 |
| `print` | 3.24 | 0.77 | 0 |

They were calibrated against Capture One's default "screen" and "print" output-sharpening presets, on 16-bit photos exported at 1000, 2000, 3000 and 8256 px: `print` is within 0.1 dB of Capture One's best value at every size; `screen`, whose amount falls as the image grows in Capture One, is the best single value (between 0.2 and 1.6 dB away). `--sharpen-sigma`, `--sharpen-gain` and `--sharpen-threshold` override a preset. They are deliberately **outside** the recipe label: after changing one, re-derive with `--overwrite`, or the sync sees the old label as current. Without `--sharpen screen|print` they are inert (a warning).

Resize and sharpening work with or without `--output-icc`: without it the source colour space is kept. The source profile is assigned explicitly before the shaping pass and again after the Lab sharpening drops it, so the output's ICC copy still describes its pixels.

### Re-deriving and names

Each output records `jxlphoto-derived:<recipe>`: `sRGB`, `AdobeRGB`, `icc-<md5[:12]>` or `keep` (no conversion), `grey` for a grey master that a conversion was asked for (never converted, and never re-derived for it), then `@long2048`, `@short1080` or `@pct50` (`+up` when an upscale was allowed), `+screen` or `+print`, and the encode record `/d<distance>e<effort>`, for example `sRGB/d4e9`. A distance below this cjxl's floor is recorded as the floor (cjxl clamps it to the same output). A streamed encode carries an `s` (`sRGB/d3e9s`). A run with another recipe **re-derives** instead of trusting, and skipping, the old file; an identical re-run with `--sync` skips normally.

- **A changed distance or effort re-derives too** (`REDERIVE_ON_ENCODE_CHANGE`, default: `True`): changing the distance or effort of a preset refreshes the existing derivatives. Labels written before v2.7.0 carry no encode record and are never re-derived for it (the run logs how many it saw and suggests one `--overwrite` pass). `--no-rederive-on-encode-change` applies a new distance or effort to new files only.
- **Only an upgrade re-derives at the same distance.** At one distance cjxl aims at the same quality, and a higher effort only buys a smaller file. A run that asks for a LOWER effort than the derivative records keeps the existing file (re-encoding would cost time and return a larger one); a higher effort re-derives it; a distance change re-derives in either direction. The run logs how many it kept. `REDERIVE_ON_LOWER_EFFORT` (default: `False`) or `--rederive-on-lower-effort` re-derives on any change.
- **Streamed and whole-image encodes rank apart.** cjxl 0.12 streams by default below effort 7, at effort 7 under distance 3, at effort 8 and 9 up to distance 0.5, and always with `--buffering 1` to `3`. A streamed effort 8 or 9 encode is effort 7's file ([measured below](#streaming-vs-whole-image-what---buffering-1-costs-measured)), so the ranking is: e7 streamed = e8/e9 streamed < e7 whole-image < e8 < e9. Derivatives made with `--buffering 1` at effort 9 are re-derived by a whole-image effort 9 run; switching from effort 9 to 7 keeps them. A record without the `s` reads as whole-image, including labels written before the mark existed: refresh those with one `--overwrite` pass.
- **A derivative at the same distance as its master** (master `d=0.05` → sRGB `d=0.05`) reads as a "downgrade", and the default policy skips it: pass `--on-downgrade convert`. The run ends with a warning saying how many files got no derivative this way and, for each reason, the option that writes them (`--jbrd-policy convert` for a JPEG archive), so a folder left empty does not read as up to date. In the wizard, a run that skipped every file ends with a line saying so, not as a plain success.
- **Names.** Use `--rename-from` and `--rename-to` to put the target in the file name ([below](#renaming-the-outputs---rename-from----rename-to)).
- **Needs:** `djxl`, `magick` and Pillow (even for Adobe RGB: the sRGB profile assigned to sources that decode without one comes from Pillow). The intermediates live in `TEMP_DIR` and are removed per file. Memory: [Memory and --workers](#memory-and---workers).
- **Decoding the masters later:** the decoder in mode 7 with `--export-subfolder 16B_JXL`. The decoder's modes 6 and 7 (without a subfolder) leave derivatives out by their `jxlphoto-derived` marker.

## Renaming the outputs (`--rename-from` / `--rename-to`)

`--rename-from TEXT --rename-to TEXT` swaps a piece of the output **file name** at planning time, with the transcoder's semantics: literal, case-sensitive, only the **first** occurrence, only in the stem (the extension never changes). A name without the token is kept, with a warning naming how many files were left alone. It applies to any run, with or without `--output-icc`: this is how the profile in the name follows a derivative.

```text
master:      16B_JXL/DSC_0013_ProPhoto.jxl
derivative:  16B_JXL_sRGB/DSC_0013_sRGB.jxl     (--rename-from ProPhoto --rename-to sRGB)
```

The name is changed **before** the run plans, so the sync finds the renamed output on the next run, the non-derivative refusal and the duplicate-output abort see the real destination, and two sources collapsing onto one renamed name abort the run (exit 2) instead of overwriting each other. The text may not contain path characters, and a rename that would leave an empty name is refused. In-place runs (mode 8, or mode 0 without an output folder) are **refused** (exit 2): a renamed "replacement" is a new file beside its source, which the next recursive scan would pick up as a fresh input while the source is never replaced.

## Memory and --workers

Most re-encodes **stream**: `cjxl` holds a little more than one row of blocks at a time, so the worker count is limited by CPU, not memory. Four situations make it encode the **whole image at once**, and then each worker's peak jumps 2.5 to 8 times:

- **effort 10 or more**, any distance;
- **effort 8 or 9** and **distance above 0.5**;
- **effort 7** and **distance 3 or more**;
- **`--buffering 0`** (any effort).

Everything else streams. Measured on 45 MP 16-bit photos, libjxl 0.12.0:

| Encode | Peak per worker |
|---|---|
| streaming (the common case) | ~1.5 GB |
| whole image, effort 7 | ~3.6 GB |
| whole image, effort 8 and up | ~12.4 GB |

**An incident that set the rule.** A scheduled run recompressed 45 MP photos at **d=3, effort 7** with `--workers 30`: the whole-image path. 30 × 3.6 GB is about **107 GB**, far above the 76.6 GB commit limit of the 64 GB machine it ran on. 314 of 681 files failed with `JxlEncoderProcessOutput failed` and `WinError 1455`, and one worker hung when the MemoryError landed in a subprocess reader thread.

**The run caps the encodes for you.** Before the pool starts it takes the **largest** file in the batch and estimates the peak of one cjxl from the distance, effort and buffering. At most as many cjxl as fit in the memory budget times `WORKER_MEMORY_FRACTION` (default: `1.0`; the estimate already sits about 10 % above the measured peak) run at once. The other steps of a file (the djxl decode, the colour, resize and sharpening recipe, ExifTool, the checks) need far less, about 1.8 GB at 45 MP, so the memory left over pays for **extra workers that prepare the next files** while the encodes run: a cjxl slot no longer sits idle while its worker decodes. The whole run stays within the budget. A run that compares pixels (`--verify-roundtrip`, a delete, an in-place run) adds no extra workers. `WORKER_MEMORY_FRACTION` of `0` turns the cap off. The log says what it did:

```text
Memory: ~N GB per cjxl (whole-image encode, 45 MP, d=3 e=7), ~M GB per file being prepared | B GB available (commit) | workers W, cjxl at a time S
--workers 30 reduced to W: ...
```

The second line is a warning; on the whole-image path it names the `--buffering 1` remedy. When nothing is left over after the slots there are no extra workers (W = S). The `Mode: ... | workers:` line at the start still shows what you asked for.

The budget (`WORKER_MEMORY_LIMIT`, default: `"both"`) is the **smaller** of two readings taken when the run starts:

- **commit**: what the system can still commit (RAM plus the pagefile). The hard limit: past it cjxl fails with `WinError 1455`. Programs left open shrink it by more than the RAM they use (a raw editor can hold 15 GB of commit while using 3 GB of RAM; a browser with many tabs, about 10 GB for about 5 GB). With a small pagefile this is the one that decides.
- **physical**: physical RAM still available (free plus standby cache). With a large pagefile the commit limit alone would allow more workers than the RAM holds, and the run would page to disk.

`"commit"` or `"physical"` uses only that reading (on Linux both read `MemAvailable`). On the 64 GB machine (cjxl 0.12, 45 MP at d=3 e=9: **11.8 GiB of commit per cjxl**, estimated 13.4), with the automatic 13.7 GB pagefile and a desktop open, about 32 GB could still be committed while about 39 GB of RAM was free, which allowed 2 workers; a fixed 32 GB pagefile raised the commit budget to about 51 GB, so RAM decided and the same run got 3. Closing other programs, or `--buffering 1`, also gives workers back. During a real run (45 MP at d=3 e=9) each cjxl peaked at 12.1 GiB, averaged 8.6 GiB and used about one CPU core; because every worker also spent about a third of its time decoding and converting, the extra workers keep the slots busy.

**If files still fail for lack of memory**, the summary says so: `N error(s) look like the system ran out of memory — lower --workers or WORKER_MEMORY_FRACTION, or use --buffering 1. Sync mode retries them on the next run.` An error that names a truncated file or an input file cjxl could not read is that file's own fault and is not counted. The failed files have no output, so the next run retries them.

**More than about 8 workers buy almost nothing.** Measured throughput (24 files, JXL → d=3 e=7):

| Workers | 1 | 4 | 8 | 8 + `--buffering 1` | 16 + `--buffering 1` |
|---|---|---|---|---|---|
| files/s | 0.23 | 0.50 | 0.61 | 0.68 | 0.73 |

`--buffering 1` (or 2 or 3) forces the streaming path at any distance and effort. What that costs depends on the effort; it is measured next.

### Streaming vs whole-image: what `--buffering 1` costs (measured)

**Tested with cjxl v0.12.0** (`4128790`, AVX2, Windows 11, 32 threads, 64 GB). cjxl's choice between the two paths is libjxl's own rule ([`CanDoStreamingEncoding`](https://github.com/libjxl/libjxl/blob/v0.12.0/lib/jxl/enc_frame.cc)) and may change in another version: re-measure with `tools/buffering_benchmark.py` after an upgrade.

Four real photos (three 45.4 MP, one 24.4 MP), converted from 16-bit ProPhoto TIFF masters to 16-bit sRGB PNG, the input of an sRGB derivative. Each was encoded at distance 3 with cjxl's default and with `--buffering 1`, then compared with the reference by [SSIMULACRA2](https://github.com/cloudinary/ssimulacra2) (higher is better; about 70 is "high quality") and Butteraugli (lower is better).

**Effort 7, d = 3** (the default is whole-image from d = 3 up):

| | default (whole image) | `--buffering 1` (streaming) |
|---|---|---|
| File size | — | **+1.2 to +2.0 %** |
| SSIMULACRA2 | — | −0.001 to +0.016 (no difference) |
| Butteraugli max / 3-norm | — | identical |
| Peak memory per file (45 MP) | 2.9 to 3.1 GB | ~1.0 GB |
| Time per file | ~4 s | ~4 s |

At effort 7 the two paths produce **the same image**; whole-image only packs it about 1.5 % tighter. Below d = 3 effort 7 already streams (d = 2.5 gave byte-identical files either way).

**Effort 9, d = 3** (the default is whole-image above d = 0.5):

| | default (whole image) | `--buffering 1` (streaming) |
|---|---|---|
| File size | — | **+7.2 to +10.3 %** |
| SSIMULACRA2 at the same distance | — | +0.4 to +2.2 |
| Peak memory per file (45 MP) | **11.4 to 11.8 GB** | ~1.0 GB |
| Time per file (wall / CPU) | 60 to 67 s / 124 s | 6 s / 40 s |

And the decisive row: **effort 9 with `--buffering 1` gives effort 7's file**: identical SSIMULACRA2 and Butteraugli to three decimals, sizes within 0.3 %. In streaming mode the extra effort-9 work does not happen. Whole-image effort 9 is a genuinely different encode: smaller and a little softer at the same distance. **At the same file size** (interpolated on the effort-7 curve, d = 3 to 3.5) it scores +0.05 to +1.1 SSIMULACRA2 above effort 7: real but small, for 3 times the CPU and 11 times the memory.

**Recommendations**

- **Effort 7** is the sensible batch setting. At d ≥ 3, `--buffering 1` costs about 1.5 % in size and nothing measurable in quality: use it whenever the memory cap lowers your workers.
- **Effort 8 or 9 only on the whole-image path**: about 8 % smaller files and a slightly better quality per byte, at about 3 times the CPU and about 11.5 GB per 45 MP worker (the run caps `--workers` to fit).
- **Never combine effort 8 or 9 with `--buffering 1`**: you get effort 7's result and pay a little more time for it. Choose effort 7 instead.
- Masters (d ≤ 0.5) are not affected: there effort 8 and 9 stream by default.

## Exit codes, logs and serve mode

| Code | Meaning |
|---|---|
| 0 | Done, no errors (skips are not errors); also a dry run |
| 1 | One or more files failed; a pre-flight check refused the run (a tool missing); or the delete gate refused the whole run (group markers unread: nothing deleted) |
| 2 | Usage error (argparse); the run aborted early (disk full); or a deleting or in-place run that checks its pixels without `djxl`, `numpy` or `imagecodecs` |
| 3 | Aborted by the user at the delete confirmation |
| 130 | Interrupted with Ctrl+C: no new file started after it, nothing was deleted after it (a multi-page group whose deletes had begun was finished first), the files in progress finished (an in-place replacement in progress completed its swap) and the summary was printed. A second Ctrl+C stops at once; Ctrl+Break, or closing the window, also stops everything at once |

The table for all four scripts is [automation.md](automation.md#exit-codes). A run that had errors names the failed files once more at its end (`Errors (N):`, WARNING lines, the first ten), for whoever reads only the last lines of a console or a log; not with `--summary-json`, where the wizard prints its own list.

- **Logs:** one file per run, `Logs\jxl_recompressor\<date>_<time>_<pid>.log` next to the scripts, or under the folder in `JXLPHOTO_LOG_DIR` ([automation.md](automation.md#logs)). Its first lines name the settings file, if any, and what it changed.
- **Serve mode:** the recompressor has none (`--serve` belongs to the encoder, the decoder and the transcoder: [automation.md](automation.md#serve-mode)).
- **`--summary-json`** is the contract `jxl_photo.py` parses after each child run ([automation.md](automation.md#summary-for-programs)).

---

Part of jxl-photo — [README](../README.md) · [MIT](../LICENSE)

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

# jxl_tiff_encoder.py

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

*This page is about the menu and the scripts. Using the window? [Find by task](README.md#i-want-to) leads to its pages.*

Batch TIFF → JPEG XL converter: it writes the **masters**. It encodes 16-bit and 8-bit TIFFs (Capture One, Lightroom, NX Studio and Photoshop exports, film scans with their IR channel, multi-page TIFFs) to JXL, lossless or lossy, keeps the EXIF and XMP, and stores the original ICC profile in the XMP, so `jxl_tiff_decoder.py` can give the exact profile back even from a lossy JXL.

A TIFF with another sample depth (10-bit, 12-bit, 1/2/4-bit, float) is refused with a reason, and its source is kept: archived unscaled, the image would come back about 16 times darker.

How to use it, step by step: [guide_archive_tiffs.md](guide_archive_tiffs.md). This page is the reference: every setting and every option of the script, with its default. The same settings for all four scripts, grouped by theme: [settings.md](settings.md).

**On this page:** [At a glance](#at-a-glance) · [Settings](#settings) · [Options](#options) · [Output modes](#output-modes) · [Thumbnails](#explorer-thumbnails-explorer_thumbnail---explorer-thumbnail) · [Colour profile](#what-the-encoder-does-with-the-profile) · [D50 patch](#d50-illuminant-patch) · [Why no conversion](#why-the-encoder-never-converts-colour-or-resizes-design-decision) · [Metadata](#metadata-what-is-copied) · [Memory and speed](#memory-and-speed) · [Multi-page TIFFs](#multi-page-tiff-support) · [Exit codes and logs](#exit-codes-logs-and-serve-mode)

## At a glance

| | |
|---|---|
| Reads | `.tif` and `.tiff`, 8 or 16 bits per sample, grey, RGB or with a 2nd or 4th channel, one page or several |
| Writes | one `.jxl` per real page (`photo.jxl`, `photo_page1.jxl`, …); the TIFF is not touched unless you ask for `--delete-source` |
| Default quality | `--distance 0.1` (near-lossless) for photos; film scans lossless; 8-bit TIFFs lossless at distances up to 0.1 |
| Needs | Python 3.9 or newer with `tifffile numpy pillow imagecodecs`; `cjxl`, `djxl`, ExifTool (12.71 or newer; an older one is warned about once per run) and ImageMagick on the PATH. Without `djxl` no round-trip check can run; without ImageMagick the Explorer thumbnail is left out and nothing else changes. Download, PATH and checks: [install.md](install.md) |
| Refused | A file the encoder cannot archive faithfully is an error for that file and its source is kept: CMYK, palette, "min-is-white", Lab and YCbCr photometrics, planar-separate TIFFs, samples that are not 8 or 16 bits (or are float), a grey page of 3 or 4 samples, an RGB page of 1 or 2, and a file with no readable page |
| Other scripts | The decoder gives the TIFF back ([README_jxl_tiff_decoder.md](README_jxl_tiff_decoder.md)); copies for sharing come from the master, not from the encoder ([why](#why-the-encoder-never-converts-colour-or-resizes-design-decision)) |

```powershell
# One file, in place (mode 0)
py jxl_tiff_encoder.py "F:\Photos\photo.tif"

# A folder (not its subfolders), into another folder
py jxl_tiff_encoder.py "F:\Photos" "F:\output"

# Capture One style export folders, all sessions below one folder (mode 7)
py jxl_tiff_encoder.py "F:\2024" --mode 7

# The same, run again later: only TIFFs newer than their JXL
py jxl_tiff_encoder.py "F:\2024" --mode 7 --sync

# Every subfolder, the JXL next to each TIFF (mode 8)
py jxl_tiff_encoder.py "F:\2024" --mode 8

# See what a run would do, without writing
py jxl_tiff_encoder.py "F:\2024" --mode 7 --dry-run
```

---

## Settings

Every setting at the top of the script. A flag, when there is one, wins over the setting for that run. **Where:** `overlay` = the settings file may change it, **safety** = never read from the settings file (flag, or an edit of the script), `script` = only at the top of the script; `speed` = it changes the time a run takes. The settings file, in short: a JSON file with one section per script, read from `JXLPHOTO_SETTINGS`, else `.jxl_script_settings.json` next to the scripts, else in your user folder; the log of each run names it and what it changed. Details, the order of the three places and the list of safety settings: [settings.md](settings.md#three-ways-to-change-a-setting) and [speed_and_checks.md](speed_and_checks.md).

```json
{"jxl_tiff_encoder": {"EXPLORER_THUMBNAIL_SIZE": 512, "SCANNER_SOFTWARE": ["SilverFast", "VueScan"]}}
```

The script checks every value again when it starts (type, range, allowed choices) and ignores what does not fit, with a warning in the log.

### Quality and encoding

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `CJXL_DISTANCE` | `--distance` | `0.1` | Distance of a master: 0 lossless, 0.1 near-lossless, higher smaller and lossier (0 to 25). [Which distance](guide_archive_tiffs.md#which-distance) | overlay |
| `CJXL_EFFORT` | `--effort` | `7` | Compression effort, 1 to 10: file size and time, not quality. 7 suits camera photos; 8 to 10 are much slower and can give larger files at high ISO | overlay · speed |
| `CJXL_BUFFERING` | `--buffering` | `None` | cjxl buffering level (libjxl 0.12 or later; ignored on older): `None` leaves it to cjxl, 0 best compression and much more RAM, 1 to 3 always stream. See [RAM per worker](#ram-per-worker) | overlay · speed |
| `CJXL_MODULAR` | `--modular` | `False` | Lossy output with the Modular encoder (`on`) instead of VarDCT. For screenshots and graphics only: on photos the quality is the same, the files up to a third larger and 20 to 100 times slower. Lossless always uses Modular | overlay |
| `SCAN_DISTANCE` | `--scan-distance` | `0.0` | Distance for film scans; `None` (`--scan-distance same`) uses `CJXL_DISTANCE`. See [Film scans are archived lossless](#film-scans-are-archived-lossless-scan_distance) | overlay |
| `SCAN_SCOPE` | `--scan-scope` | `"all"` | Which scans `SCAN_DISTANCE` covers: `"all"` or `"raw"` only | overlay |
| `EIGHT_BIT_DISTANCE` | `--eight-bit-distance` | `"auto"` | Distance for 8-bit TIFFs that are not film scans: `"auto"`, `"same"` or a number. See [8-bit TIFFs](#8-bit-tiffs-are-archived-lossless-at-low-distances-eight_bit_distance) | script |
| `EIGHT_BIT_LOSSLESS_UP_TO` | none | `0.1` | The highest run distance at which `"auto"` still archives an 8-bit TIFF lossless | script |

### Where outputs go

The mode decides where the JXL lands: [Output modes](#output-modes) below, and in full in [modes.md](modes.md).

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `CONVERTED_JXL_FOLDER` | none | `"converted_jxl"` | Mode 1: the subfolder made inside each TIFF's folder | overlay |
| `JXL_FOLDER_NAME` | none | `"JXL_16bits"` | Modes 3 and 5: the folder made for the JXLs | overlay |
| `TIFF_SUFFIX_TO_REPLACE` | none | `"TIFF"` | Mode 4: the word in a TIFF folder's name that is replaced (a whole word, case-insensitive) | overlay |
| `JXL_SUFFIX_REPLACE` | none | `"JXL"` | Mode 4: the word that replaces it | overlay |
| `EXPORT_MARKER` | `--export-marker` | `"_EXPORT"` | Modes 6 and 7: the folder name that anchors them (matched at the start or the end of a folder name, case-insensitive) | overlay |
| `EXPORT_JXL_FOLDER` | `--export-jxl-folder` | `"16B_JXL"` | Modes 6 and 7: the output folder made under the marker | overlay |
| `EXPORT_TIFF_SUBFOLDER` | `--export-subfolder` | `""` | Mode 7: only TIFFs in this subfolder of the marker folder; empty means all | overlay |
| `EXCLUDE_FOLDERS` | `--exclude-folders` | `()` | Folder names left out of discovery, in every mode. See [modes.md](modes.md#leaving-folders-out). Up to 3.0.0-beta1 only the flag has an effect, not the setting | script |
| `THUMBNAIL_SUFFIX` | `--thumbnail-suffix` | `"_thumbnail"` | Suffix of a thumbnail page's JXL (the decoder must use the same) | overlay |

### Re-runs and existing outputs

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `OVERWRITE` | `--overwrite`, `--sync` | `"smart"` | Existing JXLs: `False` skips them, `True` overwrites, `"smart"` redoes only those older than their TIFF (the same as `--sync`). `--overwrite` sets `True` | **safety** |
| `OVERWRITE_GUARD` | `--no-overwrite-guard` | `True` | Refuse to overwrite an output whose marker names another source. A renamed or moved folder reads that way too | **safety** |
| `UNDATED_OTHER_SCENE` | `--undated-other-scene` | `"refuse"` | In a run that deletes: an existing output that is not proven to hold its source's photo, where no camera wrote the capture time of both (scans). `"refuse"` keeps both (exit 1), `"replace"` writes over the older one and names it in the log ([the rule](behavior_and_limitations.md#another-photo-of-the-same-name)) | **safety** |
| `PROVENANCE_CHECK` | `--provenance` | `"path"` | How an existing output is matched to its source: `"path"`, `"content"` or `"adopt"` | **safety** |
| `ADOPT_SCAN` | `--no-adopt-scan` | `True` | With `adopt`: prove an unmarked archive against its TIFF before stamping it | **safety** |
| `ADOPT_MIN_PSNR` | none | `35.0` | With `adopt`: the dB a lossy unmarked archive must reach against its TIFF, beside the proof of its picture (a lossless one must match exactly) | **safety** |

### Deleting and verification

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `DELETE_SOURCE` | `--delete-source` | `False` | Delete each TIFF after its JXL is written, checked and, by default, decoded back to the same pixels. Every mode; irreversible | **safety** |
| `DELETE_SKIPPED` | `--delete-skipped` | `False` | With a delete: also the TIFFs whose JXL already exists and proves itself | **safety** |
| `DELETE_CONFIRM` | `--delete-confirm-off` | `True` | Ask before deleting. `--delete-confirm-off` is for programs that already asked | **safety** |
| `VERIFY_ROUNDTRIP` | `--verify-roundtrip` | `True` | Gate a delete on a decode of the JXL compared with the TIFF page. The flag also checks every page of a run that does not delete | **safety** · speed |
| `ON_IMPERFECT` | `--on-imperfect` | `"list"` | A TIFF that does not become a perfect JXL: `list` names it; `complete` also sends the original TIFF into the JXL's folder when part of the picture is left out or there is no JXL; `all` also when only metadata is left out. Copied: the TIFF stays, also in a run that deletes, unless `--move-originals` is given; a run that sends checks every page it writes ([the complete destination](guide_complete_destination.md)) | script |
| `VERIFY_LOSSY_MIN_MEAN_RATIO` | none | `0.7` | Lossy check: decoded mean over source mean must stay between this and its inverse | **safety** |
| `VERIFY_LOSSY_MIN_PSNR` | none | `20.0` | Lossy check: the lowest PSNR, in dB, that still counts as the same picture; a master asks more by its distance: 32 dB up to distance 0.1, 25 dB up to 0.25, 22 dB up to 0.5 and 20 dB above (never below `VERIFY_LOSSY_MIN_PSNR`) | **safety** |
| `MASTER_MAX_DISTANCE` | none | `0.1` | The highest distance at which a JXL may replace its TIFF; `None` is no limit. See [the section below](#a-jxl-above-distance-01-does-not-replace-its-tiff-master_max_distance) | **safety** |

### Colour and the ICC profile

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `EMBED_ICC_IN_JXL` | none | `True` | Keep the original ICC profile, byte for byte, in the JXL's XMP. `False` gives smaller files, but a lossy JXL then decodes with a generic profile | **safety** |
| `ICC_PNG_STRATEGY` | `--icc-png-strategy` | `"cautious"` | Lossy encodes: whether the PNG handed to cjxl carries the profile. See [Scanner profiles](#scanner-profiles-and-lossy-encodes) | overlay · speed |
| `ICC_PROBLEMATIC_SIZE_THRESHOLD` | none | `51200` | `"heuristic"`: profiles larger than this many bytes are not put in the PNG | overlay |
| `ICC_CACHE_DIR_OVERRIDE` | `--icc-cache-dir` | `None` | Folder of the cautious test's cache; `None` is the per-user folder | script |
| `D50_PATCH_MODE` | `--d50-patch` | `"off"` | Rewrite a near-miss D50 illuminant in the profile before cjxl: `"on"`, `"off"` or `"auto"`. See [D50 Illuminant Patch](#d50-illuminant-patch) | overlay |
| `CLEANUP_XMP_ICC_MARKER` | none | `False` | `True` clears the XMP's legacy ICC fields (`xmp-icc`, `xmp-photoshop:ICCProfile`) | overlay |

### Multi-page TIFFs, thumbnails and scans

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `MULTIPAGE_TIFF_MODE` | `--multipage-mode` | `"split"` | Pages of a multi-page TIFF: `"split"`, `"ignore"`, `"skip"` or `"split_all"`. See [Multi-Page TIFF Support](#multi-page-tiff-support) | overlay |
| `THUMBNAIL_MODE` | `--thumbnail-mode` | `"auto"` | Thumbnail pages when splitting: `"auto"`, `"scans"`, `"exclude"` or `"include"` | overlay |
| `THUMBNAIL_DROP_SOFTWARE` | none | `("Capture One",)` | `"auto"` leaves out the thumbnail page of a TIFF whose Software tag contains one of these | overlay |
| `WARN_DISCARDED_THUMBNAILS` | `--warn-thumbnail-discard` | `False` | With `"exclude"`: one warning per file whose thumbnail is dropped, not only the summary line | overlay |
| `SCANNER_SOFTWARE` | none | SilverFast, VueScan, Epson Scan, Nikon Scan, FlexColor, Frontier, EZ Controller, ScanGear, Plustek | Programs whose Software tag marks a film scan (matched anywhere in the tag, case-insensitive) | overlay |

### Metadata

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `STRIP_METADATA` | `--strip` | `False` | No EXIF, XMP, provenance or ICC copy in the JXL. The encode record stays in `xmpMM:History`. Refused with `--delete-source` (exit 2): such a JXL is not a copy of the TIFF | **safety** |
| `ENCODE_TAG_MODE` | `--encode-tag` | `"history"` | Where a visible copy of the encode record goes: `"history"` (none), `"comment"`, `"title"`, `"software"`, `"xmp"` (= history) or `"off"` | overlay |
| `EXPLORER_THUMBNAIL` | `--explorer-thumbnail` | `"auto"` | A small JPEG stored in the JXL for jxl-thumb: `"auto"`, `"on"` or `"off"`. See [Explorer thumbnails](#explorer-thumbnails-explorer_thumbnail---explorer-thumbnail) | overlay · speed |
| `EXPLORER_THUMBNAIL_SIZE` | none | `768` | Longest side of that thumbnail, in pixels | overlay |
| `EXPLORER_THUMBNAIL_MAX_SHARE` | none | `0.1` | No thumbnail when it would be more than this share of the file | overlay |
| `PRIVATE_TAG_MAX_BYTES` | none | `4096` | The largest private TIFF tag carried as a marker; a larger one rides in the tag box (the IPTC block is carried whatever its size) | script |
| `PRIVATE_TAG_BOX_MAX_BYTES` | none | `67108864` | The largest private TIFF tag or Photoshop image resource block carried in the tag box (64 MB); a page with a larger private tag keeps none of its private tags | script |
| `IPTC_TO_XMP_FILL` | none | the 15 IPTC → XMP field pairs (keywords, caption, author, title, copyright, location, …) | IPTC fields copied into the XMP when the XMP lacks them | script |

### Speed, memory and disks

| Setting | Flag | Default | What it does | Where |
|---|---|---|---|---|
| `WORKER_MEMORY_FRACTION` | none | `1.0` | The share of the memory budget that the parallel encodes may use; 0 turns the cap off. See [RAM per worker](#ram-per-worker) | overlay · speed |
| `WORKER_MEMORY_LIMIT` | none | `"both"` | What that budget is: `"both"` (the smaller of what the system can still commit and the free RAM), `"commit"` or `"physical"` | overlay · speed |
| `USE_RAM_FOR_PNG` | `--ram`, `--no-ram` | `True` | Keep the PNG handed to cjxl in memory. `False` writes it to `TEMP_DIR`: less RAM, slower | overlay · speed |
| `TEMP_DIR` | none | `None` | Folder for small temporary files; `None` is the system's. No `%` in its path, and not inside the input folder | overlay · speed |
| `TEMP2_DIR` | `--staging` | `None` | Staging folder: outputs are written there and moved to their destination. Not inside the input folder | overlay · speed |
| `VERIFY_STAGING_COPY` | none | `True` | A move out of staging to another drive is read back and compared with the staged file. `False` only in a run that does not delete (a deleting run always compares) | overlay · speed |
| `PIL_MAX_IMAGE_PIXELS` | none | `None` | Pillow's decompression-bomb limit in pixels; `None` removes it (panoramas) | script |
| `CJXL_TIMEOUT` | none | `900` | Seconds allowed for one cjxl call; a timeout is an error for that file | overlay |
| `EXIFTOOL_TIMEOUT` | none | `900` | Seconds allowed for one per-file ExifTool call (the codec's timeout unless changed) | overlay |
| `EXIFTOOL_BATCH_STALL` | none | `180` | Planning reads: stop a batch of up to 400 files when ExifTool has printed nothing for this many seconds | overlay |
| `EXIFTOOL_BATCH_TIMEOUT` | none | `1800` | Planning reads: stop a batch after this many seconds in all | overlay |
| `EXIFTOOL_STAY_OPEN` | none | `True` | Windows: keep ExifTool open and send it each file's commands, instead of starting it for each one | overlay · speed |

### Safety confirmation (DELETE_SOURCE)

Deleting is a separate opt-in from the output layout: `--delete-source` works in **every** mode. With `DELETE_CONFIRM` on, a run that can delete something asks first: type `yes` for a lossless run, or the current time as `HHMM` when any file of the run is lossy. A re-run of an already archived folder deletes nothing, asks nothing and exits `0`. What each gate proves before a TIFF goes, and what is never deleted: [guide_delete_safely.md](guide_delete_safely.md#the-confirmation).

### A JXL above distance 0.1 does not replace its TIFF (MASTER_MAX_DISTANCE)

Above a distance, a JXL is a smaller copy of the photo, not an archive of the TIFF. `MASTER_MAX_DISTANCE = 0.1` is the highest distance at which `--delete-source` may delete a TIFF:

- A TIFF encoded above it is **kept**. Its JXL is written as usual, with the same markers (`jxlphoto-src`, `jxlphoto-srcsum`) and the same encode record. The log has a `KEEP source (… above MASTER_MAX_DISTANCE …)` line for it, a warning at the start of the run and one line at the end. It is never an error, and the exit code does not change.
- Each TIFF is judged by the distance of its own class: `--distance`, `--scan-distance` (film scans) or `--eight-bit-distance` (8-bit TIFFs). In a run at `--distance 1`, the film scans, lossless by default, are still deleted; the other TIFFs are kept.
- With `--delete-skipped`, an output that already exists is judged by the distance its own encode record names: the highest `cjxl d=` of its whole chain (every `xmpMM:History` entry, `dc:Description`, `Software`), not the last one and not this run's. A master encoded at d=1 and recompressed in place at 0.05, or lossless with `--encode-tag off`, is still a d=1 image. An output whose record cannot be read, or has an entry that does not parse, keeps its TIFF. An output with no record anywhere keeps it unless it is lossless.
- A distance below what the installed cjxl can encode (0.05 from libjxl 0.12, 0.01 before; 0.05 when its version cannot be read) is judged as that one, for a page this run writes and for an existing record alike: `d=0.01` and `d=0.05` are the same encode with libjxl 0.12. So with such a cjxl a limit below 0.05 is met by `--distance 0` (lossless) only, and the log says so: encode at 0, or raise the limit to 0.05.
- `--verify-roundtrip` typed with `--delete-source`: a TIFF kept by the limit never reaches the delete gate's pixel check, so its pages are checked as in a run without `--delete-source`, before each takes its final name, with the same `>Round-trip verified page N` line in the log (a DEBUG line, not on the screen). A page that fails is an error and gets no JXL. The TIFF is kept either way. Without the flag, such a TIFF is not decoded.

Why 0.1: it is the shipped `--distance`, and colour grain stays identical only up to d=0.1. To change the limit, edit the setting in the script (`None` is no limit). It is a safety setting: the settings file never changes it, and there is no flag. To delete such a TIFF after all, encode it again at a distance within the limit with `--overwrite --delete-source`.

---

## Options

```
py jxl_tiff_encoder.py <input> [output] [options]
```

`input` is a TIFF or a folder. `output` is a folder, used by modes 0 and 2 (the other modes derive the destination from each source's folder and ignore it). Flags are spelled in full: an abbreviation is refused. Where a flag has a setting, the setting's name is in the last column and the default is the setting's.

### Choosing files and where outputs go

| Option | Default | What it does |
|---|---|---|
| `--mode N` | `0` | Output mode, 0 to 8. [Output modes](#output-modes) |
| `--export-marker NAME` | `EXPORT_MARKER` | Modes 6 and 7: the folder name that anchors them, matched at the start or the end of a folder name |
| `--export-subfolder NAME` | `EXPORT_TIFF_SUBFOLDER` | Mode 7: only TIFFs in this subfolder of the marker folder (empty = all) |
| `--export-jxl-folder NAME` | `EXPORT_JXL_FOLDER` | Modes 6 and 7: the output folder under the marker. One plain folder name: not empty, not `.` or `..`, no path characters, not matching the marker, not equal to `--export-subfolder`. Ignored, with a warning, in other modes |
| `--keep-folders` | off | Mode 2 with an output folder: each JXL goes into the same subfolder there, not all into one folder. Refused in other modes, with a delete and with an output folder inside the input. [Keeping the subfolders](modes.md#keeping-the-subfolders-in-mode-2) |
| `--exclude-folders NAMES` | setting `EXCLUDE_FOLDERS` | `;`-separated folder names left out of discovery, in every mode. Names only: an entry with `\` or `/` is refused at the start. [How the match works](modes.md#leaving-folders-out) |
| `--link leave LINK PLACE` | none | Modes 6 and 7: leave this link out, so that it no longer ends the run with exit code 1. May be given several times. [Links in the library](modes.md#modes-6-and-7) |
| `--links FILE` | none | The same for many links: a JSON file with the answers |

### Quality and encoding

| Option | Default | What it does |
|---|---|---|
| `--distance N` | `CJXL_DISTANCE` (0.1) | Distance, 0 to 25 (0 lossless). Another value is refused at the start |
| `--effort N` | `CJXL_EFFORT` (7) | Effort 1 to 10 |
| `--buffering N` | `CJXL_BUFFERING` (off) | cjxl buffering level 0 to 3 (libjxl 0.12 or later). 0 costs about 2.4 times the RAM per worker |
| `--modular on\|off` | `CJXL_MODULAR` (off) | The Modular encoder for lossy output |
| `--scan-distance D` | `SCAN_DISTANCE` (0) | Distance for film scans; `same` follows `--distance` |
| `--scan-scope all\|raw` | `SCAN_SCOPE` (all) | Which scans `--scan-distance` covers |
| `--eight-bit-distance D` | `EIGHT_BIT_DISTANCE` (auto) | `auto`, `same` or a number (0 = lossless) for 8-bit TIFFs that are not scans |

### Existing outputs and re-runs

| Option | Default | What it does |
|---|---|---|
| `--overwrite` | off | Overwrite existing JXLs |
| `--sync` | off | Redo only TIFFs newer than their JXL. Wins over `--overwrite`. The default run does the same |
| `--provenance path\|content\|adopt` | `PROVENANCE_CHECK` (path) | How an existing output is matched to its source. Detail below |
| `--no-overwrite-guard` | off | Overwrite an output whose marker names another source, with a log line per file. Refused with `--delete-source` (exit 2) |
| `--undated-other-scene {refuse,replace}` | `refuse` | Only with `--delete-source`, and only where no camera wrote the capture time of both the file and the existing output (scans): one that is not [proven to hold the same photo](behavior_and_limitations.md#what-proves-that-an-output-is-this-photos) is refused (both files stay, exit 1) or written over and named in the log. Two different capture times are never replaced so |
| `--no-adopt-scan` | off | With `--provenance adopt`: skip the check and trust the pairing. The mark says so (`jxlphoto-stamped:adopt`): before a TIFF is deleted for it, in that run or any later one, the picture is still asked |
| `--restamp-moved` | off | Only fix the recorded source path of masters whose folder was renamed or moved. Encodes nothing |
| `--restamp-then-sync` | off | `--restamp-moved`, then carry on as `--sync` in the same run |

**`--sync` is a date and a content question.** A TIFF with a new date but the same bytes its JXL was made from (a restored backup, a copied folder) is up to date and skipped, whatever `--distance` says: the master carries the SHA-256 of its TIFF (`jxlphoto-srcsum`) and the run compares it first. The log says `Sync: K of N newer TIFF(s) are the same bytes -- kept as up to date`. Nothing is written, the master's file date included, so every run reads those TIFFs again until they are saved or encoded again. A master without a readable `jxlphoto-srcsum` (made before the markers, a JPEG archive, a read that failed) is judged by the date alone. To remake a master on purpose, at another distance for instance, use `--overwrite`.

**`--provenance path|content|adopt`.** Every run refuses to overwrite an output whose marker names a different source (`foto.tif` and `foto.tiff` both write `foto.jxl`, in every mode), and one that is a lossless JPEG archive (jbrd) written by the transcoder: the second is refused whatever `OVERWRITE_GUARD` says, and so is a file that cannot be read to tell. The refusal is an error (exit 1). A markerless output is overwritten as before. A TIFF that is a reduced copy of the very JXL it would replace (a `--depth 8` or `--none` decode left beside it, say) is refused too, and no flag lifts that ([why, and what to do](behavior_and_limitations.md#a-copy-made-from-a-jxl-never-replaces-it)). With `--delete-source` in a mode that drops folders (2, 4, 5, 6, 7, and 0 with an output folder), every existing output must also prove it came from this source.

- `path` compares the recorded source location. It costs nothing and survives a file re-exported in place, but a moved folder reads as another file.
- `content` also accepts matching source bytes, so it survives moved folders, at the cost of reading and hashing every source.
- `adopt` is for an archive made before these markers existed. Each unmarked output is decoded and compared with the TIFF that would overwrite it, then stamped, so later runs are strict again. A lossless archive must decode pixel-identical; a lossy one must reach `ADOPT_MIN_PSNR` (35 dB; this toolkit's masters measure 41 to 65 dB, unrelated photos 10 to 12 dB) and also be proven, part by part, to hold this very picture, because two very dark scans are above 35 dB whatever they show ([how](behavior_and_limitations.md#when-a-lossy-jxl-is-proven-to-hold-a-picture)); a capture time or `ImageUniqueID` that both files carry and that differs refuses it whatever the pixels say. An archive written at a high distance may fall below 35 dB and is refused (the TIFF stays); `--no-adopt-scan` adopts it. One that is near enough and not proven is refused too, both files named (exit 1): give the TIFF another name, or move that JXL to another folder; do not answer it with `--no-adopt-scan`. Before a TIFF is deleted for an adopted output, in the same run or any later one, the two are compared at 35 dB and with that proof again, also with `--no-adopt-scan`, never at the floor of an output the run wrote (32 dB at distance 0.1 or less, see `--verify-roundtrip`): a mark put on a JXL later says who claimed it, not what it holds ([which marks](behavior_and_limitations.md#a-mark-that-was-put-on-a-jxl-later-deletes-nothing)). A mismatching marker always fails closed. A jbrd archive is never adopted or stamped, and neither is a file whose boxes cannot be read. Only the encoder has `adopt`.

Renamed folders and the guard: [behavior_and_limitations.md](behavior_and_limitations.md#renamed-folders-and-the-overwrite-guard).

**A JXL that records another folder** is up to date only if it is this photo's: one TIFF of each such folder is compared, in every run. A renamed folder stays quiet (`N TIFF(s) have an up-to-date JXL that records another folder: ...`); another photo of the same name is refused and named, exit code 1. [Whose file is that](behavior_and_limitations.md#whose-file-is-that-before-a-photo-is-skipped).

**`--restamp-moved` and `--restamp-then-sync`.** For each existing output whose `jxlphoto-src` names another path but whose `jxlphoto-srcsum` matches this TIFF's bytes, the record is rewritten to the new path. Pixels and file date are kept, and no `xmpMM:History` entry is written. Outputs that no longer match (renamed and edited since, or another photo of the same name) are listed and left alone. `--restamp-then-sync` reads the record of every existing master first, which takes a few minutes on a large library from a hard disk. Both are refused with `--delete-source` (or `DELETE_SOURCE = True`) and `--overwrite`, and `--restamp-then-sync` also with `--restamp-moved`. A lone `--delete-skipped` is inert: a warning, nothing deleted.

### Deleting and verification

| Option | Default | What it does |
|---|---|---|
| `--delete-source` | off | Delete each TIFF after its JXL is at its final destination and verified. Every mode. Irreversible |
| `--delete-skipped` | off | With `--delete-source`: also delete TIFFs whose output already exists and proves itself |
| `--delete-confirm-off` | off | Skip the interactive confirmation (for programs that already asked) |
| `--verify-roundtrip` | `VERIFY_ROUNDTRIP` (on for a delete) | Decode each JXL and compare it with its TIFF page |
| `--on-imperfect` | `ON_IMPERFECT` (`list`) | A TIFF that does not become a perfect JXL: `list` names it; `complete` also sends the original TIFF into the JXL's folder when part of the picture is left out or there is no JXL; `all` also when only metadata is left out. Copied: the TIFF stays, also in a run that deletes, unless `--move-originals` is given; a run that sends checks every page it writes |
| `--on-left-out`, `--on-content-out`, `--on-failed` | what `--on-imperfect` says | `list` or `send` for one class: only metadata left out, part of the picture left out, no JXL |
| `--move-originals` | off | With `--delete-source` and a class sent: once the original is in its JXL's folder, compared byte for byte and recorded, its TIFF is deleted (copy, check, delete; never a rename). Refused without `--delete-source`, without a class sent, with `--restamp-moved`, in `--serve`, and in modes 3, 4 and 8 and mode 0 without an output folder (no original is sent there). The wizard asks it on the review's *Imperfect photos* row (`[m]`, with `[D]`). [Copied or moved](guide_complete_destination.md#copied-or-moved) |

**Sending the original** (`--on-imperfect complete` or `all`): the TIFF is copied into its JXL's folder under its own name (the TIFF itself stays, also in a run that deletes; with `--delete-source --move-originals` it is deleted once its copy is checked byte for byte and recorded, never renamed), never over another file, never in place, and not in modes 3 and 4, where a copy would be converted again into a folder inside the destination. A TIFF kept by a safety rule, a policy or a failure of the environment (a tool, the disk, Ctrl+C) is never sent. A later run leaves the copy out of its sources while it is the same bytes as its TIFF, and removes it once that TIFF gets a perfect JXL. [The complete destination](guide_complete_destination.md).

**`--delete-source`** keeps a TIFF that changed on disk since this run read it, one encoded above `MASTER_MAX_DISTANCE`, one with pages the run discarded or private data its JXL does not keep as they are, and one whose output failed any check. Every KEEP is a log line with its reason. A JXL whose metadata does not hold everything the TIFF's did is also kept: the run logs `>Metadata left out | <file> | ...` and, in the KEEP line, `its JXL leaves metadata out`; what the script declares it leaves out (see "what is copied") stays silent. The end of the run adds `Metadata: N file(s) with something left out, M with an unexpected difference`, and `--summary-json` carries them as `metadata_left_out` and `metadata_unexpected`. A difference that is not declared is the file's error and the JXL never takes its final name. [What each gate proves](guide_delete_safely.md#what-each-conversion-proves-before-it-deletes).

**`--delete-skipped`** finishes an archive interrupted between the encode and the delete. It never acts on the timestamp: the output must exist, pass the integrity check and carry this source's marker, and the TIFF's bytes must still match the `jxlphoto-srcsum` in it (a TIFF replaced since, such as a restored backup, is kept: rebuild its archive with `--overwrite`). A markerless or foreign output is kept, with a line saying how to heal it. Use it with `--verify-roundtrip`: the marker proves the pairing, the round trip proves the pixels. Without `--delete-source` it does nothing and says so.

**`--verify-roundtrip`.** At `--distance 0` the pixels must match exactly; for a lossy output: it compares the brightness, the error of the whole picture and, up to distance 0.25, that of its worst part (64 x 64 pixels: 23 dB up to distance 0.1, 21 dB up to 0.25). It catches a black or wrong image and nearly every part that is black, white or grey; a part whose detail is gone or which moved by a few pixels can pass, and so can a few changed pixels. For a proof of every pixel use distance 0. The PSNR floor goes by the distance: 32 dB up to distance 0.1, 25 dB up to 0.25, 22 dB up to 0.5 and 20 dB above (never below `VERIFY_LOSSY_MIN_PSNR`). Without `--delete-source`, every page is checked before it takes its final name, and a page that fails, or cannot be checked, is an error and gets no JXL (about a quarter more time on a TIFF run). With `--delete-source`, the same check gates the deletion. A JXL this run wrote that fails it is an error (exit 1): its TIFF is kept and the JXL stays beside it as `<name>_jxlphoto-error.jxl`, never under its final name, so the next run encodes the TIFF again. No script takes a `_jxlphoto-error.jxl` as a source; delete it once you have looked at it. A lossy master that keeps its profile as an ICC blob (`ICC_PNG_STRATEGY` `always` or `heuristic`) cannot be compared, because djxl returns it in linear sRGB; the check fails for it and the log says why. Needs `djxl`, and `imagecodecs` when it gates a delete.

### Multi-page TIFFs and thumbnail pages

| Option | Default | What it does |
|---|---|---|
| `--multipage-mode MODE` | `MULTIPAGE_TIFF_MODE` (split) | `split`, `ignore`, `skip` or `split_all`. [Multi-Page TIFF Support](#multi-page-tiff-support) |
| `--thumbnail-mode MODE` | `THUMBNAIL_MODE` (auto) | `auto`, `scans`, `exclude` or `include`. [Thumbnail pages](#thumbnail-pages---thumbnail-mode) |
| `--thumbnail-suffix TEXT` | `THUMBNAIL_SUFFIX` (`_thumbnail`) | A plain suffix: empty, a path separator or `..` is refused at the start |
| `--warn-thumbnail-discard` | off | One warning per file whose thumbnail page is dropped |

### Colour and metadata

| Option | Default | What it does |
|---|---|---|
| `--icc-png-strategy S` | `ICC_PNG_STRATEGY` (cautious) | `cautious`, `heuristic`, `always` or `skip`. [Scanner profiles](#scanner-profiles-and-lossy-encodes) |
| `--icc-cache-dir DIR` | `ICC_CACHE_DIR_OVERRIDE` | Where the cautious test keeps its verdicts. Without it: `%APPDATA%\jxl-photo\icc-cache` on Windows, `~/.config/jxl-photo/icc-cache` elsewhere |
| `--clear-icc-cache` | off | Delete those verdicts and exit. Use it after replacing a profile the test has already judged |
| `--d50-patch on\|off\|auto` | `D50_PATCH_MODE` (off) | [D50 Illuminant Patch](#d50-illuminant-patch) |
| `--strip` | off | No EXIF, XMP, provenance or ICC copy; no multi-page or grayscale markers either, so split pages decode as plain files; no Explorer thumbnail. The encode record is still written to `xmpMM:History`. Refused with `--delete-source` (exit 2): the JXL is not a copy of the TIFF, so a `--strip` run never deletes ([delete safely](guide_delete_safely.md)) |
| `--encode-tag MODE` | `ENCODE_TAG_MODE` (history) | The record always goes to `xmpMM:History`; this adds a visible copy: `comment` (Explorer's Comments), `title` (dc:Description), `software` (EXIF Software). `off` records nothing and also strips any `gen=` / `cjxl d=` record the TIFF carries: the only way to discard the lineage on purpose |
| `--explorer-thumbnail auto\|on\|off` | `EXPLORER_THUMBNAIL` (auto) | [Explorer thumbnails](#explorer-thumbnails-explorer_thumbnail---explorer-thumbnail) |
| `--embed-thumbnail` | off | Deprecated and ignored: use `--explorer-thumbnail` |

### Speed, memory and disks

| Option | Default | What it does |
|---|---|---|
| `--workers N` | min(CPU threads, 16) | Parallel workers (at least 1). RAM is the real ceiling: the run lowers the count when memory is short and logs `--workers N reduced to K` |
| `--ram` / `--no-ram` | `USE_RAM_FOR_PNG` (on) | The PNG handed to cjxl in RAM (faster) or in `TEMP_DIR` (less memory) |
| `--staging DIR` | `TEMP2_DIR` (none) | Write outputs here and move them to their destination when each folder finishes. Reduces seek contention on a hard disk. An output is never half overwritten by an interrupted move; a file that appears at the final name during the move is never replaced. Refused (exit 2) inside the input folder |
| `--clean-staging` | off | Before converting, delete staging leftovers of earlier runs: only files this tool wrote, never folders, nothing touched in the last hour. Sweeps nothing while another run uses the same staging folder. Never under `--dry-run` |
| `--no-preflight` | off | Skip the space estimate. It encodes three small crops of your files to measure this batch's compression and compares the projection with the free space on the staging and destination drives; it only warns, never blocks, skips itself below 5 GB of input and counts only the TIFFs this run will encode |

### Running

| Option | Default | What it does |
|---|---|---|
| `--dry-run` | off | Show what would be converted, without writing, creating folders or deleting |
| `--summary-json` | off | Print one machine-readable line at the end: `##JXLSUM## {"ok": N, "errors": N, "metadata_left_out": N, "metadata_unexpected": N, "failures": [...], ...}`. The wizard reads it. [For programs](automation.md#summary-for-programs) |
| `--serve` | off | Serve mode for another program. [Below](#exit-codes-logs-and-serve-mode) |
| `--version` | off | Print the toolkit version and exit |

---

## Output modes

Nine modes decide where each JXL lands. The names below are the encoder's settings; the same table for all four scripts, with a tree for each mode, is in [modes.md](modes.md#folder-names-per-script).

| Mode | Finds | Writes | Example |
|---|---|---|---|
| `0` | the given file, or the files directly in the folder | next to each TIFF, or flat in `output` | `photo.jxl` |
| `1` | the same | in `converted_jxl/` (`CONVERTED_JXL_FOLDER`) inside each TIFF's folder; `output` is ignored, with a warning | `…/converted_jxl/photo.jxl` |
| `2` | every subfolder | flat in `output` (the input folder when there is none); a single file without `output` goes to `converted_jxl/` | `output/photo.jxl` |
| `3` | every subfolder | in `JXL_16bits/` (`JXL_FOLDER_NAME`) inside each TIFF's folder | `…/TIFF/JXL_16bits/photo.jxl` |
| `4` | every subfolder | in a sibling folder named like the TIFF folder with its `TIFF` word (`TIFF_SUFFIX_TO_REPLACE`) replaced by `JXL` (`JXL_SUFFIX_REPLACE`); with no such word, `_JXL` is appended and a warning says so | `Export_TIFF` → `Export_JXL` |
| `5` | every subfolder | in a sibling folder `JXL_16bits/` (`JXL_FOLDER_NAME`) | `…/JXL_16bits/photo.jxl` |
| `6` | every subfolder, only inside the export marker | `<marker>/16B_JXL/…` (`EXPORT_JXL_FOLDER`); the first folder below the marker is dropped, deeper ones are kept | `session/_EXPORT/16B_JXL/photo.jxl` |
| `7` | like 6, only the subfolder `EXPORT_TIFF_SUBFOLDER` of the marker (all, when empty) | like 6 | `session/_EXPORT/16B_JXL/photo.jxl` |
| `8` | every subfolder | next to each TIFF | `…/session/photo.jxl` |

- Modes 3, 4 and 5 also take a single file. Modes 6 and 7 need a folder. A file whose output would fall outside the input tree (modes 4 and 5, for a file at the root) gets a warning.
- Two TIFFs that would write the same output (`foto.tif` and `foto.tiff` do, in any mode; the modes that drop the folder structure make it likely) stop the run before the first file, with exit 2; the log names the pair.
- **Modes 6 and 7 only read inside the marker.** The marker is the first folder that matches `EXPORT_MARKER` at or below the input folder, else the closest one above. TIFFs in a decoder's output folder below it (`16B_TIFF`, `TIFF_16bits`, `converted_tiff`) are skipped, because encoding a decoded TIFF again at a lossy distance loses a generation. Examples with several presets writing to different folders, and what counts as the marker: [modes.md](modes.md#modes-6-and-7).
- **`--exclude-folders`** leaves named folders out of every mode: [modes.md](modes.md#leaving-folders-out).

Two presets can write to different folders with `--export-subfolder` and `--export-jxl-folder`, for instance a separate print export encoded at another distance:

```powershell
py jxl_tiff_encoder.py "F:\Photos\2025" --mode 7 --export-subfolder TIFF16 --distance 0.05
py jxl_tiff_encoder.py "F:\Photos\2025" --mode 7 --export-subfolder Print --export-jxl-folder PRINT_JXL --distance 0.5
```

---

## Explorer thumbnails (`EXPLORER_THUMBNAIL`, `--explorer-thumbnail`)

Windows Explorer has to decode a JXL to show its thumbnail. A lossy JXL carries a 1:8 preview of itself that [jxl-thumb](https://github.com/rsilvabr/jxl-thumb) reads in about 75 ms; a lossless one has none, so its thumbnail means decoding the whole file: about 1.8 s per 45 MP photo on a hard disk.

So the encoder stores a small JPEG of the image inside its outputs: 768 px on the long side (`EXPLORER_THUMBNAIL_SIZE`), converted to sRGB from the photo's own profile. jxl-thumb 0.2.0 or later shows it in about 2 ms instead of decoding the photo.

- **Where it is.** In a box of the JXL container of its own, an ISO BMFF `uuid` box, right before the image data. Other programs skip a box they do not know: viewers, djxl, ExifTool edits (which keep it). The toolkit's own box reorder keeps it there too. It is not in the EXIF on purpose: a 768 px JPEG does not fit the 64 KB EXIF segment of a JPEG, and djxl, which copies a JXL's EXIF into the JPEG it writes, fails on such a file.
- **It cannot go stale unnoticed.** The box records a fingerprint of the image data it was made from (`jxlphoto-thumbnail:v1:<bytes>:<hash>`: the codestream's length and a hash of its first 64 KiB). jxl-thumb shows the thumbnail only while that still matches the file. Metadata edits never touch the image data, so they keep it valid.

| `EXPLORER_THUMBNAIL` / `--explorer-thumbnail` | Stores one in |
|---|---|
| `auto` (default) | every output when jxl-thumb is Explorer's handler for `.jxl` for your Windows user (lossy thumbnails get about 25 times faster too: about 50 ms down to 2); lossless outputs (`--distance 0`) only when it is not: they gain the most, and are ready if you install it later |
| `on` | every output, whatever is installed |
| `off` | none |

`auto` reads the registry once per run and the log says so when it covers lossy outputs. The environment variable `JXLPHOTO_JXL_THUMB=1` or `0` overrides the check (for making files for another PC).

Measured on 100 photos of 45 MP on a hard disk, cold: a lossless folder 176 s → under 2 s; on an SSD, warm, per file: lossless 1100 → 1.7 ms, lossy 52 to 76 → 1.7 ms. The cost is about 90 KB per file (0.05 % of a lossless 45 MP JXL, 1 % of a d=1 one) and about 2 s per 45 MP lossless encode, about 1.2 s per lossy one (djxl and ImageMagick). Without `djxl` or ImageMagick the run says so once and stores none. `--strip` never stores one.

**Small files get none**, even with `on`: an image no larger than the thumbnail, or a file where the thumbnail would be more than `EXPLORER_THUMBNAIL_MAX_SHARE` (10 %) of its size. Those decode fast anyway.

Files that already exist get theirs from the recompressor's `--refresh-explorer-thumbnails` (or menu 6 of `jxl_photo.py`), which changes nothing but the thumbnail and the place of the EXIF, and keeps each file's date: see [README_jxl_recompressor.md](README_jxl_recompressor.md#options). Why Explorer and some viewers show what they show: [messages.md](messages.md#viewers).

---

## What the encoder does with the profile

With a lossy encode, cjxl by default converts the ICC profile to native primaries and drops the profile's own detail (curves, copyright). The JXL then decodes with a generic profile. So the encoder keeps the original in the XMP and the decoder puts it back. Why it is built this way: [design_notes.md](design_notes.md#the-original-icc-travels-in-the-xmp). What you see in a viewer: [guide_archive_tiffs.md](guide_archive_tiffs.md#what-is-kept).

1. The profile is read from the TIFF with ExifTool. By default the same bytes go to the XMP and to the PNG handed to cjxl. Only with `--d50-patch auto` or `on` does the PNG get a copy with the header illuminant rewritten, while the XMP keeps the original ([D50](#d50-illuminant-patch)).
2. The original is stored as a `jxlphoto-iccprofile:<base64>` item in `dc:Relation`, next to the toolkit's other markers (`EMBED_ICC_IN_JXL`). The base64 text is not meant to be read; it is the exact binary profile. Files written by v2.18.x or older keep it in the XMP `CreatorTool` as `ICC:<base64>`: still read, and a new encode moves it ([metadata_written.md](metadata_written.md#the-icc-copy-jxlphoto-iccprofile)).
3. The encode record (`gen=1 | cjxl d=0.1 e=7`) goes to the output's `xmpMM:History` entry, appended on every encode: re-encoding a TIFF the decoder made, at the same distance and effort, adds a second entry, because decode-then-encode is where a generation of loss happens. `gen=N` counts the lossy entries and is rebuilt from the chain on every write, never incremented. Files written by v2.23.x or older keep the chain in `dc:Description` (the Title); it is still read there.
4. A lossless encode (`d=0`) stores the profile in the codestream too. When cjxl refuses the profile (the PNG reader rejects a cut profile or a CMYK or Lab profile on RGB pixels, or libjxl rejects one whose header illuminant is far from D50), the page is encoded once more without it, with a warning (`cjxl refused the page's ICC profile ...; encoding again without it — the profile is kept in XMP only`): the pixels as they are, the profile in the XMP only, which the decoder reads. Any other cjxl failure is an error for that page.

To check what a JXL carries: `exiftool -XMP-dc:Relation photo.jxl` (the `jxlphoto-iccprofile:` item) and `exiftool -XMP-xmpMM:HistoryParameters photo.jxl` (the record). More checks: [guide_archive_tiffs.md](guide_archive_tiffs.md#check-a-round-trip-yourself).

### Scanner profiles and lossy encodes

Some scanner profiles (SilverFast `SFprofT`, VueScan) are very large (over 50 KB) with huge tables. With such a profile in the PNG, cjxl can make a lossy encode about one stop too dark, though the same profile works in Photoshop. The workaround is to leave the profile out of the intermediate PNG's `iCCP` chunk: the pixels are then encoded as plain RGB, and the original profile is still kept in the XMP, so the decoder restores it. The JXL itself may show shifted colours in some viewers until it is decoded to a TIFF. Why, and how the test works: [design_notes.md](design_notes.md#scanner-profiles-and-the-cautious-icc-test).

| `ICC_PNG_STRATEGY` | Behaviour | When |
|---|---|---|
| `cautious` (default) | Each profile not seen before is tested once with a small 8-bit and 16-bit round trip, and the verdict is cached. A grey profile is tested on a grey image. A test that cannot run (cjxl or djxl killed, a timeout, a cjxl that fails on the same image without the profile too, such as a full temp disk) gives no verdict: that file keeps its profile in the XMP only and nothing is cached. The test files go to `TEMP_DIR` when it is set | Mixed camera and scanner libraries; the default |
| `heuristic` | Leave the profile out when it is larger than `ICC_PROBLEMATIC_SIZE_THRESHOLD` or its class is `scnr` | A faster rule-based fallback |
| `always` | Always put the profile in the PNG | Normal camera images, when the JXL must display right in viewers |
| `skip` | Never put it there | The safest for pixels; the JXL's colours may look wrong until decoded |

`skip` means "no profile in the PNG", not "skip the file". It applies to lossy encodes only; lossless always keeps the profile. The cache is a JSON file, one entry per profile, in `%APPDATA%\jxl-photo\icc-cache` on Windows and `~/.config/jxl-photo/icc-cache` elsewhere (`--icc-cache-dir` or `ICC_CACHE_DIR_OVERRIDE` change it; `--clear-icc-cache` empties it).

```powershell
py jxl_tiff_encoder.py "F:\Scans" --mode 7 --distance 0.1 --icc-png-strategy cautious
```

---

## D50 Illuminant Patch

Every ICC profile has an illuminant field in its header (bytes 68 to 79), and the ICC specification requires D50 there, in sRGB and Adobe RGB as well. Kodak's `ProPhoto.icm`, the ProPhoto RGB profile that Windows ships and that Capture One embeds in a ProPhoto export, stores it 2/65536 off. The patch rewrites those 12 bytes to the exact value in the copy handed to cjxl; the copy stored in the XMP always stays the original.

**It is off by default** (`D50_PATCH_MODE = "off"`), and `--d50-patch auto` turns it on for one run. Measured on real encodes, lossless and lossy, the patch never changed a pixel: no colour engine tested (littleCMS, ImageMagick, libjxl 0.11 to 0.13) reads that header field in a conversion, and cjxl accepts Kodak's profile as it is. Left off, the only trace is a libpng warning inside cjxl (`PCS illuminant is not D50`), and a lossless master keeps the TIFF's profile byte for byte in its codestream too. Masters written with the patch need nothing done. What it is and why: [design_notes.md](design_notes.md#the-d50-patch).

| `D50_PATCH_MODE` / `--d50-patch` | Behaviour |
|---|---|
| `off` (default) | Never patch: cjxl gets the TIFF's profile as it is |
| `auto` | Patch only a near-miss illuminant: each of X, Y and Z within 4/65536 of the specification (such as Kodak's `ProPhoto.icm`). Decided from the profile itself, with no extra ExifTool call |
| `on` | Patch every profile, including one far from D50 |

A profile far from D50 (Capture One's `PhaseOne RGB(Trinitron G18 D50).icm`, for one) is left as it is by `auto` and counted as "other illuminant". A profile that already carries the exact bytes comes out unchanged in every mode. In a v4 profile with a Profile ID, the patch makes that ID invalid.

The run's summary counts the profiles it saw:

```
Done: 42 OK | 0 overwrites | 0 skipped | 0 errors
D50 patch: 40 already correct | 2 near-D50 left as is (mode: off)
```

`skipped` in the `Done` line counts only files you asked to skip (`--multipage-mode skip`, a thumbnail-only file under `--thumbnail-mode exclude`, a file outside the export marker in modes 6 and 7). A TIFF that cannot be read is reported apart, as an error:

```
ERROR | UNREADABLE (not converted) | scan_099.tif | no readable pages (corrupt or truncated TIFF)
Done: 41 OK | 0 overwrites | 0 skipped | 1 errors
WARNING | Corrupt: 1 file(s) were damaged or had no readable pages and were NOT converted:
```

It counts in `errors`, the run exits `1`, and no JXL is written for it. A dry run counts it in `errors` and still exits `0`. In `--summary-json` it is in `unreadable_files`, not in `failures`.

---

## Why the encoder never converts colour or resizes (design decision)

The encoder has no colour conversion, resize or sharpening, by design. It writes the master: the same pixels as the TIFF (up to the distance), the same profile, the same metadata. Every output carries `jxlphoto-src` and `jxlphoto-srcsum`, the proof that "this JXL is this TIFF" on which `--delete-source` relies, and the decoder can only restore the TIFF from a master that is the TIFF. Lighter copies are made from the master by the other scripts, and never carry that proof ([design_notes.md](design_notes.md#the-encoder-writes-masters-only)):

| You want | Use |
|---|---|
| A lighter JXL in another colour space or size | `jxl_recompressor.py --output-icc … --resize-long … --sharpen …` |
| A JPEG or PNG to share or print | `jxl_jpeg_transcoder.py --icc-profile … --resize-long … --sharpen …` |
| A TIFF in another colour space | `jxl_tiff_decoder.py --matrix --target-icc …` |

---

## Metadata: what is copied

The encoder copies the TIFF's EXIF and XMP into the JXL as they are stored, and then adds its own fields. What it writes, field by field: [metadata_written.md](metadata_written.md#the-fields-at-a-glance).

- **EXIF:** the page's own EXIF as one block: every tag keeps its type and its bytes, and nothing is added; for a multi-page TIFF each page gets its own (see below). Most camera maker notes are copied by ExifTool, which corrects their offsets ([the rule](behavior_and_limitations.md#the-masters-exif-is-the-tiffs-as-stored)).
- **XMP:** the TIFF's XMP packet is written into the JXL as a block, so a namespace ExifTool can read but not write (SilverFast's) survives. Then, as targeted edits: one `xmpMM:History` entry with the encode record, and the `jxlphoto-*` items in `dc:Relation` (source, page, depth, scan class, origin, the ICC copy, …). The TIFF's own ratings, keywords and captions stay as they are; the record goes into the Title only with `--encode-tag title`, after the caption.
- **IPTC:** a JXL has no IPTC box, so the fields the XMP lacks are copied into the XMP, and the whole block rides as a `jxlphoto-tifftag:33723` marker the decoder writes back.
- **Private TIFF tags** (code 32768 and up) that ExifTool cannot copy ride as `jxlphoto-tifftag` markers, each up to `PRIVATE_TAG_MAX_BYTES` (4 KB). A larger one, and a Photoshop image resource block (tag 34377) over 4 KB (a Lightroom or Photoshop TIFF's, with its preview), rides in the **tag box**, a `uuid` box of the master holding each tag's type and bytes as stored, up to `PRIVATE_TAG_BOX_MAX_BYTES` (64 MB); the decoder writes them back byte for byte, and a delete first checks that the box holds the TIFF's tags as they are. A page with a private tag larger than that (Affinity Photo's document) keeps none of them, and the log says so. **Not carried at all:** Photoshop layers (tag 37724), images in SubIFDs, and a pointer to another place of the file. For the first two, and for private tags left out, `--delete-source` and `--delete-skipped` keep the TIFF (`KEEP source`).
- **Left out:** `--strip` writes none of this ([Options](#colour-and-metadata)).

Where the exceptions to "everything is copied" are, such as what a JXL cannot hold: [behavior_and_limitations.md](behavior_and_limitations.md#what-a-jxl-cannot-hold).

---

## Memory and speed

With `USE_RAM_FOR_PNG = True` (default), the PNG handed to cjxl lives in RAM: the disk sees one TIFF read and one JXL write per file. With `--staging` on an SSD, JXLs are written to fast storage and moved when each folder finishes, which removes random-write contention on a hard disk. The staging folder and `TEMP_DIR` must be outside the input folder, or the run stops with exit 2: what a stopped run leaves there would be taken as a source. What each speed setting costs and risks: [speed_and_checks.md](speed_and_checks.md).

### RAM per worker

Measured with libjxl 0.12.0: peak memory of the whole process tree (Python and `cjxl`) with `--workers 1`, lossless, `USE_RAM_FOR_PNG = True`, on real 16-bit ProPhoto exports. Divide your RAM budget by these to pick `--workers`.

| Source | Effort | Buffering | RAM per worker | Time | JXL size |
|---|---|---|---|---|---|
| 24 MP (6048×4032) | 7 | default | 0.87 GB | 19.7 s | 68.8 % |
| 24 MP | 9 | default | 0.99 GB | 79.9 s | 68.6 % |
| 24 MP | 7 | `0` | 2.31 GB | 141.5 s | 67.8 % |
| 24 MP | 9 | `0` | 3.14 GB | 351.0 s | 67.0 % |
| 45 MP (8256×5504) | 7 | default | 1.73 GB | 36.8 s | 66.3 % |
| 45 MP | 9 | default | 1.55 GB | 168.7 s | 66.8 % |
| 45 MP | 7 | `0` | 4.24 GB | 278.6 s | 65.4 % |
| 45 MP | 9 | `0` | 5.05 GB | 632.9 s | 65.4 % |
| 93 MP scan (11170×8355) | 7 | default | 3.19 GB | 75.4 s | n/a |
| 93 MP scan | 9 | default | 3.32 GB | 415.8 s | n/a |

JXL size is a percentage of the source TIFF. Peak-memory sampling has a few percent of noise: the 45 MP effort 9 figure landing just under effort 7 is noise, not a real inversion. **Megapixels drive RAM, not effort.** Effort 7 to 9 barely moves memory but costs 2 to 5 times the time. Budget roughly 35 to 40 MB of RAM per megapixel, per worker.

#### Exception: the whole-image threshold

"Megapixels drive RAM" holds on the streaming path, which the default (`CJXL_BUFFERING = None`) uses. cjxl encodes the whole image at once, which takes 2.5 to 8 times the RAM, when effort is 10 or more, when effort is 8 or 9 and the distance is above 0.5, when effort is 7 and the distance is 3 or more, or with `--buffering 0`. Measured on 45 MP 16-bit photos: 4 workers at d=1, e=9 used 47.6 GB (about 11.6 GB per worker), against about 1.3 GB per worker at d=0.05, e=9.

The run estimates this from the largest page and the settings, and **lowers `--workers` by itself** so the jobs fit in the smaller of the commit limit and the free physical RAM (`WORKER_MEMORY_LIMIT`) times `WORKER_MEMORY_FRACTION`. It logs a `Memory: ...` line and warns `--workers N reduced to K`. The estimate includes what the script's own process holds per worker (the page and its PNG, about 0.7 GB at 45 MP). To force streaming when you need the lower peak, use `--buffering 1`: at effort 7 the files come out about 1.5 % larger at the same quality; at effort 8 or 9 streaming gives effort 7's result, measured in [Streaming vs whole-image](README_jxl_recompressor.md#streaming-vs-whole-image-what---buffering-1-costs-measured). Masters at d up to 0.5 stream at effort 8 and 9 anyway.

The safe worker count depends on image size, not only on the machine. On 64 GB, at effort 9 with default buffering:

| Source | 30 workers | Comfortable ceiling |
|---|---|---|
| 24 MP | about 30 GB | 30 or more |
| 45 MP | about 47 GB, tight | about 25 |
| 93 MP scan | about 100 GB, pages badly | about 15 |

**`--buffering 0` does not pay for itself.** It costs 2.5 to 3.3 times the RAM and 3.8 to 7.6 times the time to return 1 to 1.6 percentage points of file size. At 45 MP it gives the same 65.4 % at effort 7 and effort 9. That is why it is off by default.

### Lossy: same RAM, a fraction of the time

The same photos at `--distance 0.05`:

| Source | Effort | Buffering | RAM per worker | Time | JXL size |
|---|---|---|---|---|---|
| 24 MP | 7 | default | 0.86 GB | 8.1 s | 19.4 % |
| 24 MP | 9 | default | 0.92 GB | 9.4 s | 19.4 % |
| 24 MP | 9 | `0` | 6.53 GB | 42.3 s | 20.6 % |
| 45 MP | 7 | default | 1.56 GB | 13.1 s | 17.4 % |
| 45 MP | 9 | default | 1.56 GB | 15.4 s | 17.4 % |
| 45 MP | 9 | `0` | 12.09 GB | 74.5 s | 18.7 % |

RAM is the same as lossless, so size `--workers` from either table. What collapses is time: effort 9 goes from 79.9 s to 9.4 s at 24 MP and from 168.7 s to 15.4 s at 45 MP, and 7 to 9 costs about a second here. This holds below the threshold above. **Never combine `--buffering 0` with lossy:** at effort 9 it costs 7 to 8 times the RAM and about 4.7 times the time and produces a larger file.

### 8-bit sources: much faster, barely lighter

The same photos converted to 8 bits:

| Source | Effort | RAM per worker | vs 16-bit | Time | vs 16-bit |
|---|---|---|---|---|---|
| 24 MP 8-bit | 7 | 0.69 GB | −21 % | 6.4 s | 3.1× faster |
| 24 MP 8-bit | 9 | 0.95 GB | −4 % | 13.2 s | 6.1× faster |
| 45 MP 8-bit | 7 | 1.40 GB | −19 % | 11.8 s | 3.1× faster |
| 45 MP 8-bit | 9 | 1.36 GB | −12 % | 24.7 s | 6.8× faster |

Bit depth is a speed lever, not a memory one: encoding is 3 to 7 times faster, but RAM falls only 4 to 21 %, because cjxl works in an internal representation that does not shrink with input depth. Size the worker count from the 16-bit figures either way. Every figure on this page is measured on libjxl 0.12.0.

---

## Multi-Page TIFF Support

Multi-page TIFFs are handled explicitly instead of silently dropping pages. Many TIFFs are multi-page without looking like it: Capture One and most scanners append a preview page, and film scanners add an IR or mask page.

| `--multipage-mode` | Behaviour |
|---|---|
| `split` (default) | One JXL per real page: `photo.jxl`, `photo_page1.jxl`, … A TIFF with one real page gives exactly `photo.jxl`. Thumbnail pages follow `--thumbnail-mode` |
| `ignore` | Only page 0; the rest is dropped. Not silent: a warning per file (capped at 20 per run) and a total in the summary (`Multi-page: DISCARDED N page(s) from M TIFF(s)`) |
| `skip` | Skip any TIFF with more than one real page |
| `split_all` | Every page, always including thumbnails: the same as `split` with `--thumbnail-mode include`, which it overrides |

A TIFF with a real page that the mode dropped (`ignore`, or a page that was not encoded) is never deleted by `--delete-source`, in any mode; a thumbnail page left out on purpose does not block it. Images in SubIFDs are not encoded either (only the main IFD chain is read): such a file is logged (`SubIFD image(s) NOT encoded`) and kept by every delete gate. A grey page of 3 or 4 samples, or an RGB page of 1 or 2, is refused: archived, it would lose what its channels were.

A 2nd or 4th channel (alpha, or the IR channel of an RGB+IR scan) reaches cjxl as alpha, and lossy encodes keep the colour under it (`--keep_invisible`; density cost only). The channel's `ExtraSamples` role is recorded as `jxlphoto-extrasamples:<v>` (`0` unspecified, such as IR; `1` associated alpha; `2` unassociated alpha) so the decoder gives it back. A page with such a channel and no `ExtraSamples` tag at all, as in VueScan's RGBI scans, is recorded as `0`, as TIFF 6.0 reads it; masters written by v2.30.2 or older carry no marker, and every later step took the IR for transparency ([known_issues.md](known_issues.md)).

Split pages carry a group marker (`jxlphoto-mpg:<id>`), so the decoder rebuilds the multi-page TIFF only from genuinely split files: `scan.jxl` and `scan_page2.jxl` named by hand are never merged. The id identifies this split, not only its source: it covers the set of pages the split produces, so a re-encode with the same page structure keeps it (the outputs overwrite each other, which is what a sync is for) and a different set of names gets a new one. Each page also carries `jxlphoto-page:<N>` (the TIFF page index, authoritative over the file name), `jxlphoto-pages:<N>` (how many JXLs the split produced: it lets the decoder tell a complete split from a truncated one; the thumbnail a mode dropped is not counted) and `jxlphoto-thumb` on thumbnail pages. When every existing sibling in the destination carries this source's older id, new pages take that id so the archive stays one group (an INFO line says so); mixed or missing markers get the new one. If the destination holds JXLs that look like pages of a previous split of the same source and are not part of this run, the run warns and names them; nothing is removed automatically (`<name>_page1.jxl` can be an independent file). What the decoder does with them: [README_jxl_tiff_decoder.md](README_jxl_tiff_decoder.md#multi-page-tiff-reconstruction).

### Thumbnail pages (`--thumbnail-mode`)

A thumbnail is a reduced copy of another page (TIFF `SubfileType` reduced or sub-IFD). When splitting, a kept thumbnail gets the suffix `THUMBNAIL_SUFFIX` (`photo_page1_thumbnail.jxl`).

| Mode | Keeps the thumbnail page of |
|---|---|
| `auto` (default) | every TIFF, except those whose Software tag contains a name in `THUMBNAIL_DROP_SOFTWARE` (`Capture One`, which adds a tiny preview to every export) |
| `scans` | film scans only: the Software tag contains a name in `SCANNER_SOFTWARE`, or the TIFF has an IR channel or page, or neither a Software tag nor camera EXIF ([the scan rule](#film-scans-are-archived-lossless-scan_distance)) |
| `exclude` | none |
| `include` | every TIFF |

Both lists sit at the top of the script; the match is a case-insensitive "contains". Why keep a reduced copy at all: scanner software can depend on it. SilverFast shows "Loading..." in its browser, instead of the picture, for a scan that lost its thumbnail page.

**A thumbnail page left out comes back rebuilt.** For each thumbnail page a run leaves out (`auto` on a Capture One export, `exclude`), the JXL of the main page records its place, size, depth, colour samples and SubfileType (`jxlphoto-droppedpage`); nothing of the page itself is kept. Only a grey or RGB page that is not JPEG-compressed is recorded (the JPEG preview the decoder adds to a TIFF is not a page of the original). The decoder rebuilds a page of that size from the main image, in sRGB and with no profile of its own, as Capture One's own preview is. The JXL count, `jxlphoto-pages` and the `--verify-roundtrip` lines do not change. Masters written by v2.31.0 or older have no record: their TIFF comes back with one page fewer ([known_issues.md](known_issues.md)).

**Leaving out another program's thumbnail.** Capture One is the default because it is the program known to add a tiny preview page to every export. To treat another program the same way, add a word of its Software tag to `THUMBNAIL_DROP_SOFTWARE` — in the wizard, menu 9 → script settings (`.jxl_script_settings.json`), or at the top of the script — for example `("Capture One", "Lightroom")`. Check first that the program really writes a thumbnail page (`exiftool -a -G1 -SubfileType <file>`: a `Reduced-resolution image` entry; many exports have one page only, and then the setting changes nothing). Add only an editor whose thumbnail is a disposable preview: the page comes back rebuilt in sRGB, not as it was. Never add scanner software: its thumbnail page matters to the scanner's own browser and is kept exactly.

**Two things `auto` and `scans` never do:**

- Add a thumbnail to an archive this run does not rewrite. A TIFF whose main JXL is skipped (a sync that finds it up to date, or no `--overwrite`) keeps the layout it was archived with, so a split never gets a lone new page beside an older group. To add the thumbnails to older scan archives, run once with `--overwrite` on those folders.
- Fail on a thumbnail they cannot encode. The decoder appends a JPEG (YCbCr) preview to every single-page TIFF it writes; archiving such a TIFF again leaves that preview out instead of reporting an error. `include` keeps every thumbnail page but that preview, and reports an error for one that cannot be encoded.

**Pages a TIFF no longer has.** When a run rewrites every page of a TIFF and the new layout has fewer pages than the archive it replaces (a re-archive with `--thumbnail-mode exclude --overwrite`, a photo exported again from Capture One, a scan saved again without its IR page), a leftover thumbnail page is removed after the run (`Removed a thumbnail page left by an earlier encode of …`): only a file named like one of that TIFF's pages, carrying that TIFF's `jxlphoto-src` and a group id the new pages lack, and only while the TIFF still exists. A leftover real page is never deleted: the run names it (`… KEPT; check it`) and counts it in the summary.

**Dropped thumbnails are not warned per file.** A mode that leaves a thumbnail out does what was asked, so it prints one summary line (`Thumbnails: excluded N thumbnail page(s) from M TIFF(s)`, with the reason). `--warn-thumbnail-discard` adds the file names. The suffix must be a plain filename suffix; an empty one, a path separator or `..` is refused at the start.

### Where the first master came from (`jxlphoto-origin`)

Every JXL this script writes records what the first master of the photo was made from, as `jxlphoto-origin:tiff8` or `tiff16` in `dc:Relation`. The other scripts add `jpeg`, `png8`, `png16`, `jxl-lossy` and `jxl-lossless` for their inputs. It is written once and then carried forward: an input that already names an origin keeps it, and an input the toolkit touched before the marker existed stays unknown (absent means unknown, never a guess). `--strip` drops it. Only the recompressor's `--on-regeneration` guard reads it; no delete gate does. Every value and what each script does with it: [metadata_written.md](metadata_written.md#the-fields-at-a-glance).

Each master also carries `jxlphoto-codesum`, a checksum of its picture data. Every script that later reads the JXL (decoder, recompressor, the transcoder's exports) refuses one whose picture data no longer matches it, as an error: [behavior and limitations](behavior_and_limitations.md#a-jxl-changed-since-it-was-written-is-an-error-never-decoded-replaced-or-deleted-on-its-word).

### Processing history (`xmpMM:History`)

Every output this script writes, and those of the other three, gains one `xmpMM:History` entry: the action (`converted`, or `derived` for a derivative), the time, `SoftwareAgent` (`jxl-photo <version> (<repo link>) with libjxl <version>`) and `Parameters` (the script, the conversion and the encode record). Earlier entries the file already had (Capture One, an earlier run) are kept. Nothing in the toolkit reads it back to decide anything, except the encode record in it. The exact format and how to read it: [metadata_written.md](metadata_written.md#processing-history-xmpmmhistory).

### Per-page ICC, EXIF and XMP

- **ICC:** each page is encoded with its own effective profile (the page's own tag; a page after the first without one inherits IFD0's for the colours). Such pages carry `jxlphoto-icc:inherited`, so the decoder can rebuild them without a profile tag.
- **XMP:** a page with its own XMP packet gets it; a page without one gets page 0's.
- **EXIF:** each page's JXL gets that page's own EXIF **as the TIFF stores it**: the encoder builds the block from the page's IFD0, ExifIFD, InteropIFD and GPS and writes it whole (every tag with its type, count and bytes, unknown tags included, nothing added); only the layout tags and what rides as a `jxlphoto-tifftag` token are left out. A page after the first with no ExifIFD or GPS of its own gets page 0's and carries `jxlphoto-exif:inherited`. SilverFast's maker note and one that is plain text hold no offset and go in with the block, byte for byte, whatever camera the TIFF names. Any other maker note is copied by ExifTool, which moves it and corrects its offsets; one ExifTool cannot copy cleanly goes in as stored, at its own place in the EXIF, with a WARNING (`Maker note as stored`), or is left out (`Not carried`, marked in the JXL, a delete keeps the TIFF) when it cannot sit there and its offsets depend on it. A tag the block cannot hold (over 1 MiB, a 64-bit or IFD type) is said per file (`Not carried`) and a delete keeps the TIFF. Masters written by v2.31.0 or older had a few EXIF values rewritten and tags added or dropped by ExifTool's copy, and those of v2.31.0 or older gave every page page 0's XMP and the last page's ExifIFD ([known_issues.md](known_issues.md)).
- In a folder with `%` in its name the same rules hold.

### Grayscale and SubfileType

A single-channel page is encoded as grayscale and flagged `jxlphoto-grayscale`; the original `SubfileType` (such as 4 for a mask) is recorded so the decoder restores the page's role. An inherited RGB profile is not applied to a grayscale page, which avoids libpng `iCCP` errors on scanner IR and mask pages.

### Film scans and their scanner software

A SilverFast scan (image, 1:8 thumbnail, IR page) archived with the defaults and decoded back opens in SilverFast with its IR channel, dust removal (iSRD) and browser icon recognised, as the original did (checked on a slide and a negative, also after the master was recompressed). What that takes:

- the IR page keeps its role (`SubfileType` 4, `jxlphoto-subfiletype`);
- the thumbnail page is kept (`--thumbnail-mode auto`);
- **the XMP travels as one block.** SilverFast keeps its IR and iSRD settings in an XMP namespace of its own, which ExifTool can read but not write; a field-by-field copy dropped it, and SilverFast then no longer saw an IR channel;
- **private TIFF tags** (SilverFast's 35243 and 35244, for instance) ride as `jxlphoto-tifftag` markers and are written back on the same page: byte-sized and numeric types. Up to 4 KB each they ride as markers; a larger one rides in the JXL's tag box (a `uuid` box with its `jxlphoto-tagbox` mark), up to `PRIVATE_TAG_BOX_MAX_BYTES` (64 MB). Only a tag above that keeps none of the page's private tags, and the log says so; a tag that points to another place of the file is never carried (an INFO line names it); Photoshop's layers (tag 37724) are not carried: the JXL holds the flattened image. In those cases `--delete-source` and `--delete-skipped` keep the TIFF (`KEEP source`, also shown by `--dry-run`); no flag releases it;
- **the IPTC block** (tag 33723): the fields the XMP lacks are copied into it, and the whole block rides in a `jxlphoto-tifftag:33723` marker, whatever its size. A SilverFast scan whose capture date lives only in the IPTC keeps it as `XMP-photoshop:DateCreated`;
- **the Photoshop image resources** (tag 34377): up to 4 KB (most scanner programs write a 28-byte caption digest) ride in a `jxlphoto-tifftag:34377` marker and come back byte for byte; a larger block (Lightroom and Photoshop TIFFs keep a preview there) rides in the tag box, byte for byte, up to 64 MB; above that it is left out: the run says so for that file (`Not carried`), a warning at the end says how many, and `--delete-source` keeps such a TIFF. So does DNG private data (tag 50740). An IPTC block that lives only inside it is copied into the XMP like the IPTC tag's. The zeros Windows Photos reserves for edits in place (tag 59932) are not carried.

Other scanner programs were not tested. If yours relies on something else, test one file before converting a whole archive. Masters of such scans written by v2.31.0 or older lack the numeric private tags and the later IPTC bytes ([known_issues.md](known_issues.md)).

### Film scans are archived lossless (`SCAN_DISTANCE`)

A film scan gets its own distance, in the same run as every other TIFF: `SCAN_DISTANCE = 0` (lossless) by default, `--scan-distance` per run. A scan is a TIFF whose Software tag names a program in `SCANNER_SOFTWARE`, or that has an IR channel (an IR or mask page, or a 2nd or 4th channel that is not alpha), or that has neither a Software tag nor camera EXIF (an exposure, an aperture or a focal length). The last rule is what lab scans and Epson Scan look like. A TIFF without either tag that carries the 160×120 thumbnail page cameras write is taken for a camera TIFF that lost its tags, not a scan, and is marked `jxlphoto-scan:no` so the recompressor does not take its master for an old lab scan.

A TIFF with neither tag is still a guess, and the run says so: before the first encode (counting only the TIFFs it will write, so a sync over an archived library stays quiet) and again in the summary, it counts the scans at the scan distance by reason (scanner software, an IR page, guessed) and lists the folders of the guessed ones with how to opt out (`--scan-distance same`). A wrong guess costs space, not quality.

Why lossless: a scan can only be redone by scanning again, a "final" scan is often the only copy left, and a raw negative gets heavy processing after the archive (inversion, curves) that magnifies a loss invisible in the file ([shown on a negative](film_scans.md)). A 91 MP negative (image, thumbnail and IR): TIFF 739 MB, lossless JXL about 440 MB, `d=0.05` 107 MB, `d=0.1` 72 MB.

- `--scan-distance same` (or `SCAN_DISTANCE = None`): scans follow `--distance` like any TIFF.
- `--scan-scope raw` (`SCAN_SCOPE = "raw"`): only raw scans keep the scan distance: the scanner's own ICC profile (class `scnr`), no profile at 16 bits, or an IR channel. A final scan (converted to an output profile such as sRGB or Adobe RGB, or 8-bit) follows `--distance`. Doubtful cases fall on the raw side, where a mistake costs space, not quality.

Every page of a scan carries `jxlphoto-scan:raw` or `jxlphoto-scan:final`, which the recompressor reads: it never re-encodes a scan lossy unless asked (`--on-scan`). The delete gate and `--verify-roundtrip` check each output at the distance it was encoded at (bit-exact for a lossless scan), and the space preflight counts scans at their full size.

### 8-bit TIFFs are archived lossless at low distances (`EIGHT_BIT_DISTANCE`)

An 8-bit TIFF is small lossless: about 43 MB for 45 MP, a quarter of a 16-bit one. At `d=0.05` it comes out larger than that, and at `d=0.1` lossy saves only about a quarter ([measured on 40 photos](file_sizes.md#every-distance-from-a-16-bit-and-an-8-bit-tiff)). So an 8-bit TIFF that is not a film scan gets its own distance, in the same run as the others:

- `EIGHT_BIT_DISTANCE = "auto"` (default): lossless when the run's distance is `EIGHT_BIT_LOSSLESS_UP_TO` (0.1) or less, the run's distance above it. A run at `d=0.1` archives its 16-bit TIFFs at 0.1 and its 8-bit ones lossless; a run at `d=0.5` archives both at 0.5.
- `--eight-bit-distance same` (or `"same"`): 8-bit TIFFs follow `--distance`.
- `--eight-bit-distance 0.3` (a number): that distance for every 8-bit TIFF (0 = always lossless).

"8-bit" is page 0's `BitsPerSample`. Film scans keep `SCAN_DISTANCE`, whatever their bit depth. Before the first encode (only the TIFFs it will write) and again in the summary, the run counts the 8-bit TIFFs encoded at another distance than `--distance`; the encode record (`cjxl d=0.0`) says what each file got. The delete gate and `--verify-roundtrip` check each output at that distance. A master archived at the run's distance before this rule existed is judged at the new one by `--delete-skipped`: the refusal names `--eight-bit-distance same`.

### Examples

```powershell
# Encode only page 0 (a TIFF with more pages is then never deleted by --delete-source)
py jxl_tiff_encoder.py "E:\photos" "E:\photos_jxl" --mode 2 --multipage-mode ignore

# Skip any TIFF that has more than one real page
py jxl_tiff_encoder.py "E:\photos" "E:\photos_jxl" --mode 2 --multipage-mode skip

# Split pages and leave thumbnails out, listing each file whose thumbnail was dropped
py jxl_tiff_encoder.py "E:\photos" "E:\photos_jxl" --mode 2 --thumbnail-mode exclude --warn-thumbnail-discard

# Keep thumbnail pages for scans only
py jxl_tiff_encoder.py "E:\photos" "E:\photos_jxl" --mode 2 --thumbnail-mode scans

# Every page, thumbnails included, with another suffix
py jxl_tiff_encoder.py "E:\photos" "E:\photos_jxl" --mode 2 --multipage-mode split_all --thumbnail-suffix "_thumb"
```

---

## Exit codes, logs and serve mode

| Code | Meaning |
|---|---|
| `0` | Success: all files converted or legitimately skipped. A dry run exits `0` once it starts, also when it counts unreadable TIFFs as errors |
| `1` | One or more files failed, or a TIFF could not be read |
| `2` | Aborted or refused: duplicate output destinations, invalid arguments, a `MASTER_MAX_DISTANCE` that is not a number from 0 to 25 or `None`, a staging folder or `TEMP_DIR` inside the input folder, a `%` in the temp folder. Outranks `1` |
| `3` | The delete confirmation was declined |
| `130` | Interrupted with Ctrl+C: no file starts after it, the files in progress finish, no source is deleted after it, the summary is printed. A second Ctrl+C stops at once |

The same table for all four scripts: [automation.md](automation.md#exit-codes). A run with errors names the failed files once more at its end (`Errors (N):`, warning lines, the first ten); not with `--summary-json`.

**Logs.** Each run writes `Logs/jxl_tiff_encoder/YYYYMMDD_HHMMSS_<pid>.log` next to the script (`JXLPHOTO_LOG_DIR` moves it). The first line shows the settings the run uses:

```
Mode: 7 | Effort: 7 | Distance: 0.1 (lossy/VarDCT) | RAM PNG: True | Staging: disabled | Overwrite: smart | Tag: history | D50 patch: off | delete_source=OFF | Multi-page: split | Thumbnail: auto | Workers: 16
```

The last lines hold the `Done:` summary, the D50 counts and the path of the log. More: [automation.md](automation.md#logs).

**Serve mode (`--serve`).** For a program that converts many files one call at a time. Started once with the options every file shares, it reads one JSON job per line on stdin (`id`, `input`, `output`: absolute paths, the output folder must exist) and answers one JSON line per job on stdout, each job run exactly like a single call. The first line is `{"serve": 1, "version": "<version>", "script": "jxl_tiff_encoder.py"}`; at the end of input the last line is `{"end": true, "jobs": N, "failed": M}` and the process exits `0`. It never deletes and never asks, so it exits `2` before the first job with `--delete-source`, `--delete-skipped`, `--delete-confirm-off`, `--clean-staging`, `--restamp-moved`, `--restamp-then-sync`, `--clear-icc-cache`, `--provenance adopt`, a help or version request, or with `DELETE_SOURCE` or `DELETE_SKIPPED` set to `True` in the script, or a `%` in the temp folder. The protocol, with an example: [automation.md](automation.md#serve-mode).

```powershell
python jxl_tiff_encoder.py --serve --mode 0 --distance 0.1 --workers 1 --verify-roundtrip
```

---

Part of [jxl-photo](../README.md) · [MIT License](../LICENSE)

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

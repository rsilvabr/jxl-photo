# Manifests — running a list of folders

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

*This page is about the menu and the scripts. Using the window? [Find by task](README.md#i-want-to) leads to its pages.*

A manifest is a CSV where **each row is one folder, processed as its own run** —
its own child process, its own log, its own failure domain. It is how you
convert `D:\Photos\2024`, `D:\Photos\2025` and `D:\Photos\2026` in one session, give each folder its
own mode, or its own output recipe.

The CSV is **re-read on every run**: add a row in Excel in the morning and that
night's scheduled run already picks it up. That is the main reason to schedule a
manifest instead of a plain folder.

Two ways to run one:

- **Interactively:** menu `4` (Folder list) → pick the task → the CSV → the
  review (or `[M]` in the mode step of a New job).
- **Unattended:** inside a preset (`--run-preset`), which is what Task Scheduler
  runs: see [Manifest → preset → Task Scheduler](#manifest--preset--task-scheduler-end-to-end).

**On this page:** [Create one](#creating-a-manifest) · [The four columns](#the-four-base-columns) · [Optional columns](#optional-columns-absent-vs-empty-vs-filled) · [Per row or per run](#what-is-per-row-and-what-is-run-wide) · [Recipes](#recipes) · [What is checked](#what-is-checked-before-anything-runs) · [Deleting](#deleting-originals-from-a-manifest) · [The result](#reading-the-result) · [On a schedule](#manifest--preset--task-scheduler-end-to-end) · [What can be left out](#cheat-sheet--what-can-be-omitted)

## Creating a manifest

### Option A — let Auto Mode generate it (recommended)

`[1] New job` → task → source folder → `[A]` (Auto Mode) in the mode step →
`[P] Generate manifest CSV` writes `manifests\manifest_YYYYMMDD_HHMMSS.csv`
next to `jxl_photo.py`, already with:

- one row per folder that holds origin files — modes 6/7 get one row per
  `_EXPORT` folder, and the recursive modes get only the *outermost* folders
  (each child already walks the whole tree, so subfolder rows would convert
  everything several times);
- the `Mode` and `Direction` cells filled;
- the optional columns the direction/modes accept, present and **empty** — you
  only fill what differs (see below);
- UTF-8 **with BOM**, so Excel opens non-ASCII folder names (Japanese, accents)
  correctly instead of as mojibake.

`[V]` shows the list before you run it:

![A folder list in the terminal: two export folders, each with its source, its destination and mode 7](images/manifest.png)

`[V] View manifest` shows the latest one as a table.

### Option B — write it by hand

A minimal manifest is four columns:

```csv
Source,Destination,Mode,Direction
D:\Photos\2024,,3,tiff2jxl
D:\Photos\Maceió trip (2023),,3,tiff2jxl
D:\Photos\São Luís beach,,3,tiff2jxl
D:\Photos\2024 横浜 [final],,3,tiff2jxl
D:\Photos\京都 嵐山 best 10%,,3,tiff2jxl
```

Write folder names exactly as they are: accents, Japanese, `[ ]`, spaces,
parentheses and `%` need no quotes and no escaping. Only a comma inside a path
needs the cell in double quotes, as in any CSV.

Rules that apply to the file itself:

- **Name and location:** to be runnable from the menu the file must be named
  `manifest_*.csv` and live in `manifests\` next to `jxl_photo.py` — the picker
  lists them newest first.
- **Encoding: UTF-8.** Generated files carry a BOM; hand-written ones load with
  or without it. In Excel, save as **`CSV UTF-8 (comma delimited)`**. Plain
  `CSV` writes the system ANSI codepage and `Unicode Text` writes UTF-16: the
  wrapper *refuses* both, and says which one it met, rather than guess an
  encoding and run against a wrongly-decoded path (these paths drive a
  converter that can delete sources).
- **Separator: commas.** A file Excel saved with `;` (it does in some
  languages) or with tabs (`Text (Tab delimited)`) is refused when it loads,
  with a message that names the separator. Excel's own first line, `sep=,` (or
  `sep=;`), is ignored.
- **Comments:** a row whose `Source` is empty or starts with `#` is ignored.
- **Relative paths** resolve against the CSV's own folder, not against wherever
  the wrapper happened to start (a scheduled run starts in
  `C:\Windows\System32`). `..` anywhere in a path refuses the whole manifest.
- **Header:** the first row is skipped as the header only when it names at
  least one of `Destination`/`Mode`/`Direction` — a data folder that happens to
  be called `source` is not eaten, and a deleted header does not silently lose
  entry #1.
- **Unknown column names after `Direction`** refuse the whole file: a typo like
  `Resise` must not be silently ignored, or you would believe the resize
  happened.

* * *

## The four base columns

| Column | Can it be empty? | Meaning |
|--------|------------------|---------|
| `Source` | **No** — an empty cell turns the row into a comment | Input folder (a file also works in the flat modes 0/1). |
| `Destination` | Yes — empty falls back to `Source` | Only honored by modes **0** and **2**; every other mode computes its own output location, and a value here is ignored (the wrapper warns, and a Destination equal to the Source is not passed to the script in those modes at all). Mode 2 wants a real destination: empty ⇒ Destination = Source, which flattens the tree next to the originals (for `jxl2jxl` the wrapper refuses the manifest before the first row; the recompressor refuses it too). A **file** Source with an empty Destination writes where its script's mode puts a single file — in mode 2, `converted_jxl\` next to it for TIFF → JXL and JXL → JXL, next to it for JXL → TIFF and the JPEG/PNG directions. |
| `Mode` | Yes — empty = auto-detect (legacy behaviour) | 0–8, per row; different folders can use different modes (see [the modes](modes.md#the-modes-at-a-glance)). Excel's `7.0` is accepted; a fraction like `7.5` is refused, not truncated. |
| `Direction` | Yes, per row — but if *no* row fills it, the file is legacy and only assumed to match, with a warning | `tiff2jxl`, `jxl2tiff`, `jpeg2jxl`, `jxl2jpeg`, `jxl2png` or `jxl2jxl`, in any capitalisation (`JXL2JPEG` is read as `jxl2jpeg`). Every filled cell must equal the workflow you start: a TIFF→JXL manifest can never be replayed by a JXL→TIFF session, and one file never mixes two directions. |

* * *

## Optional columns: absent vs empty vs filled

All optional columns live **after `Direction`**, and all of them understand the
same three states — but what an **empty cell** means depends on the family:

| State | Derivative columns (`OutputICC`, `Resize`, `Sharpen`, `RenameFrom`, `RenameTo`) | Export columns (`ExportMarker`, `ExportSubfolder`, `ExportJxlFolder`) |
|-------|------|------|
| **Column absent** from the CSV | The wizard's/run's answer applies to every row | Same |
| **Cell empty** | The option is **not applied on that row** — it also *clears* the wizard's answer: the row runs plain | The row **keeps the run's value** (marker/subfolder/output folder) — filling one row never resets the others |
| **Cell filled** | Overrides the wizard's answer for that row only | Overrides the run's value for that row only |

Any invalid value refuses the **whole manifest before anything runs**, with the
row and column named — a typo must never become a silent "option not applied".
So do a column named twice in the header and a value in a column that has no
name in the header.
The confirmation preview lists each row's recipe next to it
(`sRGB · long:2048 · screen`).

### Derivative columns — `jxl2jxl`, `jxl2jpeg`, `jxl2png` only

A value in any other direction refuses the manifest, and the generator only
writes these columns in these three directions.

| Column | Values | Effect on that row |
|--------|--------|--------------------|
| `OutputICC` | `sRGB`, `AdobeRGB`, or a path to a `.icc`/`.icm` file (relative anchors to the CSV folder) | Colour-converted 16-bit derivative, converted from the source's own profile. |
| `Resize` | `long:2048`, `short:1024`, `50%` — add `+up` to allow upscaling (`long:3000+up`) | Resize the output, aspect ratio kept. |
| `Sharpen` | `none`, `screen`, `print` | Output sharpening after the resize. |
| `RenameFrom` / `RenameTo` | Literal text — no path characters, no `..` | The first occurrence of `RenameFrom` in the output **file name** becomes `RenameTo` (case-sensitive). `RenameTo` requires `RenameFrom` on the same row. The two columns go together: a manifest with one of them and not the other is refused when it is read (an empty cell = no rename on that row). Refused on a bit-exact `jxl2jpeg` recovery row (the recovered JPEG keeps the original file name). |

The safety rules of a direct run apply per row:

- A **resize/sharpen** row can never run in place (mode 8, or mode 0 with
  Destination = Source) and never deletes its source — combined with a delete
  answer, the whole manifest is refused up front. A bit-exact JPEG recovery
  refuses resize/sharpen entirely — and a `RenameFrom` on it is refused too,
  up front, for the same reason (the recovered JPEG keeps its original name).
  An `OutputICC` cell on such a row is **ignored with a warning** instead of
  refused: there is no pixel to convert, and the recovered JPEG keeps the
  original bytes, colour included. A row with an `OutputICC` cell counts as a
  colour conversion all the same, so its source is not deleted either.
  Pick the lossy JXL→JPEG conversion for those rows.
- An **`OutputICC`-only** row keeps its conversion but receives no
  `--delete-source`, while the plain rows keep it.
- In `jxl2jxl`, **rename** rows also cannot run in place.
- The duplicate-output guard sees the **renamed** names, so a rename that would
  land two rows on the same file aborts before anything is written.

There is **no manifest column for re-deriving on distance/effort change**: the
wizard's / preset's answer (`REDERIVE_ON_ENCODE_CHANGE` and its CLI flags)
applies to every derivative row of a run.

### Export columns — marker, subfolder and output folder per row

| Column | Directions | Effect on that row |
|--------|------------|--------------------|
| `ExportMarker` | All six | Detect and scan that row under this export marker instead of the run's. |
| `ExportSubfolder` | All six (only mode 7 uses it) | Passed to the child as `--export-subfolder`. A filled cell on a row whose `Mode` is present and not 7 refuses the manifest (mode 6 processes every subfolder by design); a legacy row without a Mode cell is accepted. |
| `ExportJxlFolder` | `tiff2jxl`, `jxl2jxl`, `jxl2jpeg`, `jxl2png` | Names the modes-6/7 output folder for that row: `--export-jxl-folder` for the encoder and the recompressor, `--export-jpeg-folder` for a JXL → JPEG/PNG row (e.g. `JPG_mobile` instead of the transcoder's `JPEG_recovered`). The decoder has no such flag — a value on a `jxl2tiff` or `jpeg2jxl` row refuses the manifest. |

Values must be **one plain folder name** — no path separators, no `..`, not
blank. The wrapper validates the name of every mode 6/7 row before the first
row runs, against the row's own marker and input subfolder: for `tiff2jxl` and
`jxl2jxl` rows the child's default name is checked too, for `jxl2jpeg` and
`jxl2png` rows only a filled `ExportJxlFolder` cell (the child checks its own
setting when it starts). To ask for the script's own default on a single row, write its name
(e.g. `16B_JXL`); to process every subfolder, put mode **6** on that row.

`ExportSubfolder` is also the fix for the mode-7 warning: a hand-written mode-7
row whose Source sits **above** the marker cannot derive its subfolder, and its
child would then process *every* subfolder of the marker — mode 6 wearing a
mode-7 label. Attended runs warn and can be declined; unattended presets are
refused. Filling the column on that row resolves it.

### `ExcludeFolders` — folder exclusions per row (`tiff2jxl`, `jxl2tiff` only)

| Column | Directions | Effect on that row |
|--------|------------|--------------------|
| `ExcludeFolders` | `tiff2jxl`, `jxl2tiff` only | The row's `';'`-separated folder NAMES, passed to the child as `--exclude-folders`. The encoder and the decoder are the only children with that flag — a **filled** cell in any other direction refuses the manifest. |

Its cell is a **hybrid** between the two families above: it follows the export
columns' "empty keeps the run's value" rule, and adds an explicit "no
exclusion" value, because the run's answer can legitimately be a list that
does not suit one row:

| State | Meaning on that row |
|-------|---------------------|
| **Column absent** from the CSV | The run's `--exclude-folders` answer applies; without one, the setting `EXCLUDE_FOLDERS` of the script |
| **Cell empty** | The row **keeps the run's value** (same convention as the Export columns) |
| **Cell `-` or `none`** | **No exclusion on that row** — the run's answer does not apply here, nor does the setting |
| **Cell filled** | That row's own list, **overriding** the run's value |

Like the flag itself, the cell takes folder **names**, not paths: any `;`
entry containing `\` or `/` refuses the whole manifest. A cell holding only
`;` characters (with no name) reads as **empty** — it filters nothing in the
children, so the row keeps the run's value instead of silently erasing it.
(The generator writes the column, empty, for `tiff2jxl`/`jxl2tiff`
manifests only.)

### `KeepFolders` — the subfolders stay (mode 2)

| Column | Directions | Effect on that row |
|--------|------------|--------------------|
| `KeepFolders` | all | `yes` writes each file into the same subfolder of the Destination (`--keep-folders`), instead of the whole tree into one folder |

An empty cell keeps the run's value (normally off), `no` turns it off for that
row, anything else refuses the manifest. `yes` belongs to a **mode 2** row with
a Destination outside its Source: in another mode, with an empty Destination, with
one that is the Source, above it or inside it, or with a run that deletes, the
manifest is refused before the first row.
[What it does](modes.md#keeping-the-subfolders-in-mode-2).

The generator never writes the column. A version older than 3.0.0 does not know
it and refuses the whole list, rather than write every subfolder into one.

The collision skip-check reasons per row: disjoint trees under different
markers still skip the full output scan, while two marker folders that nest
(one row's `_EXPORT` next to another row's `_EXPORT\SITE`) force it. The
wrapper's collision walk also applies each row's own `ExcludeFolders` value
before resolving outputs, so an excluded file — which the child would never
process — cannot abort the run as a phantom collision.

* * *

## What is per-row and what is run-wide

Only the CSV cells differ between folders. Everything the wizard asks after you
pick the manifest applies to **every** row: workers, distance/effort/quality,
multi-page policy, downgrade/regeneration policies, staging, expert flags — and
the delete behaviour, which is deliberately run-wide (see below). If two folders
need different *encoding settings*, that is two runs, not one manifest.

Per-row: `Source`, `Destination`, `Mode`, and the ten optional columns.

* * *

## Recipes

### 1. Nightly sync of the whole library (the auto-generated shape)

```csv
Source,Destination,Mode,Direction
D:\Photos\2024,,6,tiff2jxl
D:\Photos\2025,,6,tiff2jxl
D:\Photos\2026,,6,tiff2jxl
```

Mode 6 processes only what sits inside `_EXPORT` folders; Destination is
ignored. Disjoint Sources like these skip the collision scan, so the run starts
converting immediately instead of walking three libraries first.

### 2. Different modes per folder

```csv
Source,Destination,Mode,Direction
D:\Scans\Lençóis Maranhenses [film],,3,tiff2jxl
E:\Delivery\Porto de Galinhas wedding,D:\Delivery\Porto de Galinhas JXL,2,tiff2jxl
D:\Photos\2026,,6,tiff2jxl
```

Row 1 keeps the tree (each subfolder gets its own output subfolder), row 2
flattens a whole tree into one output folder ([`KeepFolders`](#keepfolders--the-subfolders-stay-mode-2) keeps its subfolders; Destination required — mode 2 is
one of the two modes that honor it), row 3 follows the marker.

### 3. Two folders under one `_EXPORT`, each writing its own output folder

```csv
Source,Destination,Mode,Direction,ExportJxlFolder
D:\Photos\_EXPORT\A,,6,tiff2jxl,PRINT_JXL
D:\Photos\_EXPORT\B,,6,tiff2jxl,SCREEN_JXL
```

Empty cells in the export family keep the run's value, so only the differing
column needs filling. (`ExportJxlFolder` exists for `tiff2jxl`, `jxl2jxl`, `jxl2jpeg` and `jxl2png`.)

### 4. Capture One tree: one row per export subfolder (mode 7)

```csv
Source,Destination,Mode,Direction,ExportSubfolder,ExportJxlFolder
D:\Photos\2025 伏見稲荷 [final]\_EXPORT\16bit,,7,tiff2jxl,16bit,JXL_16bit
D:\Photos\2025 伏見稲荷 [final]\_EXPORT\AdobeRGB,,7,tiff2jxl,AdobeRGB,JXL_AdobeRGB
```

Hand-written mode 7: bake the subfolder into the Source **and** name it in the
column. Either one alone works, but the explicit column protects the row if the
child's `EXPORT_*_SUBFOLDER` default is ever edited, and a Source above the
marker with neither degrades to mode 6 (see the warning above).

Give each row its own `ExportJxlFolder`. Mode 7 drops the subfolder level, so
both rows would otherwise write into the same `_EXPORT\16B_JXL`, and a photo
exported in both recipes would land twice on one file: the wrapper refuses
such a manifest before anything is written.

### 5. Web derivatives from JXL masters (sRGB, 2048 px, sharpened)

```csv
Source,Destination,Mode,Direction,OutputICC,Resize,Sharpen,RenameFrom,RenameTo
D:\Photos\2026\_EXPORT\site,D:\Photos\2026\_EXPORT\site_web,2,jxl2jpeg,sRGB,long:2048,screen,ProPhoto-g22,sRGB
D:\Photos\2026\_EXPORT\blog,D:\Photos\2026\_EXPORT\blog_web,2,jxl2jpeg,sRGB,long:1024,screen,,
```

The rename replaces the first occurrence of `RenameFrom` in the output file
name: `DSC_0001_ProPhoto-g22_v1` becomes `DSC_0001_sRGB_v1`, whereas `ProPhoto`
alone would give `DSC_0001_sRGB-g22_v1`. Row 2 leaves the rename columns
empty: not applied on that row. Pick the
**lossy** JXL→JPEG conversion when the wizard asks — a bit-exact recovery
cannot be resized. Derivative rows never delete their sources; a manifest that
answers "delete originals" is refused up front while they are present.

### 6. Recompress the archive in place

```csv
Source,Destination,Mode,Direction
D:\Photos\2024,,8,jxl2jxl
D:\Photos\2025,,8,jxl2jxl
```

Mode 8 in `jxl2jxl` **replaces the masters** (nothing stays side by side): the
wizard charges the HHMM token before the run, and a preset carrying it is
refused unattended. To schedule a recompression, use a non-replacing mode
(1–7) instead.

### 7. A whole library, end to end: masters, a 16-bit sRGB copy, phone JPEGs

Three manifests over the same year folders, each saved as a preset and run in
this order. Capture One exports 16-bit ProPhoto TIFFs
into each event's `_EXPORT` folder; everything else is made from them.

**Masters** (`tiff2jxl`; preset at `d=0.05`, effort 7) — every TIFF under an
`_EXPORT` becomes `_EXPORT\16B_JXL\<name>.jxl`; two folder names that hold old
TIFFs are left out:

```csv
Source,Destination,Mode,Direction,ExcludeFolders
D:\Photos\2024,D:\Photos\2024,6,tiff2jxl,OLD_TIFFs;OLD_PADDED
D:\Photos\2025,D:\Photos\2025,6,tiff2jxl,OLD_TIFFs;OLD_PADDED
D:\Photos\2026,D:\Photos\2026,6,tiff2jxl,OLD_TIFFs;OLD_PADDED
```

**A light 16-bit sRGB copy** (`jxl2jxl`; preset at `d=0.7`, effort 7) — read
from `_EXPORT\16B_JXL`, written to `_EXPORT\sRGB`, with the profile swapped in
the file name (`DSC_0001_ProPhoto-g22_v1.jxl` → `DSC_0001_sRGB_v1.jxl`):

```csv
Source,Destination,Mode,Direction,OutputICC,Resize,Sharpen,RenameFrom,RenameTo,ExportSubfolder,ExportJxlFolder
D:\Photos\2024,D:\Photos\2024,7,jxl2jxl,sRGB,,,ProPhoto-g22,sRGB,16B_JXL,sRGB
D:\Photos\2025,D:\Photos\2025,7,jxl2jxl,sRGB,,,ProPhoto-g22,sRGB,16B_JXL,sRGB
D:\Photos\2026,D:\Photos\2026,7,jxl2jxl,sRGB,,,ProPhoto-g22,sRGB,16B_JXL,sRGB
```

**JPEGs for the phone** (`jxl2jpeg`, the lossy conversion; preset at quality
70) — also from the masters: sRGB, 2048 px on the long side, screen
sharpening, into `_EXPORT\JPG_mobile`:

```csv
Source,Destination,Mode,Direction,OutputICC,Resize,Sharpen,RenameFrom,RenameTo,ExportSubfolder,ExportJxlFolder
D:\Photos\2024,D:\Photos\2024,7,jxl2jpeg,sRGB,long:2048,screen,ProPhoto-g22,sRGB,16B_JXL,JPG_mobile
D:\Photos\2025,D:\Photos\2025,7,jxl2jpeg,sRGB,long:2048,screen,ProPhoto-g22,sRGB,16B_JXL,JPG_mobile
D:\Photos\2026,D:\Photos\2026,7,jxl2jpeg,sRGB,long:2048,screen,ProPhoto-g22,sRGB,16B_JXL,JPG_mobile
```

One event folder then looks like this:

```
2025 京都 嵐山 [final]\_EXPORT\
├── TIFF16\DSC_0001_ProPhoto-g22_v1.tif        ← from Capture One
├── 16B_JXL\DSC_0001_ProPhoto-g22_v1.jxl       ← master
├── sRGB\DSC_0001_sRGB_v1.jxl                  ← 16-bit sRGB copy
└── JPG_mobile\DSC_0001_sRGB_v1.jpg            ← 2048 px JPEG
```

On a 45 MP event (64 photos, medians): TIFF 249 MB, master 37 MB, sRGB copy
6.2 MB, phone JPEG 0.4 MB.

- **Order matters:** the copies are made from the masters, so the masters run
  first ([one scheduled `.cmd` for all three](automation.md#several-presets-in-one-run)).
- **The re-runs are cheap.** Each preset syncs: only a TIFF newer than its
  master is encoded again, and only a master newer than its copy is converted
  again. A copy whose recipe (colour, size, sharpening, distance) changed is
  remade by itself.
- **Mode 7 with `ExportSubfolder` = `16B_JXL`** is what keeps the copies from
  reading each other: the sRGB and JPEG runs read only the masters' folder.
- The presets carry the run-wide settings (distance, effort, JPEG quality,
  workers, sync, and the overwrite guard off if you rename event folders: see
  [Renamed folders](behavior_and_limitations.md#renamed-folders-and-the-overwrite-guard));
  the manifests carry what differs per row.

* * *

## What is checked before anything runs

Each row runs as a **separate child process**, and a child can only see its own
entry — so everything that spans two rows is checked by the wrapper first:

**Load-time** (each refuses the whole manifest, naming the row/column):
encoding and separator; unknown column names; a column named twice; a value
under no column name; `RenameFrom` without `RenameTo` (or the reverse); Direction mismatch;
Mode out of range or fractional; `..` in a path; invalid option values;
`ExportSubfolder` on an explicit mode ≠ 7.

**Planning-time:**

- **Source overlaps** — equal or nested Sources re-process the same files as
  two child processes. Nesting only counts when the *outer* entry's mode
  recurses (modes 0/1 are flat), and identical Sources always count. A Source
  behind a link that stands in the Source of a mode 6 or 7 row is no overlap:
  these modes go through no link ([modes.md](modes.md#modes-6-and-7)). Attended:
  loud warning, confirmation defaulting to No. Unattended preset: refused.
- **Duplicate outputs** — two rows whose files would land on the same output
  (the guard sees the *renamed* names) abort the run before anything is
  written. The scan that proves this is expensive, so it is skipped when a
  collision is impossible: rows that write inside their own Source tree (modes
  1/3/8, mode 0 in place, 6/7 whose marker sits below the Source) with
  non-overlapping Sources — a **file** Source counts as its folder, so two
  file rows of one folder (`a.tif`, `a.tiff`) always scan.
  Modes 2/4/5 always scan; mode 0 with a real
  Destination scans; 6/7 rows sharing a marker dir scan; nested per-row
  markers scan. For TIFF → JXL the scan also knows the split pages: with the
  run's multi-page mode `foto.tif`'s second page writes `foto_page1.jxl`, so a
  `foto_page1.tif` in another row landing in the same folder is a collision
  (only those page-shaped names get their TIFF header read).
- **Output vs Source** — an entry whose Source *is* another entry's (future)
  output folder would process files the other entry just wrote: refused/warned
  like the other guards.
- **Derivative combinations** — the in-place/delete refusals listed with the
  derivative columns.
- **Mode 7 above the marker** — the warning/refusal listed with
  `ExportSubfolder`.
- **In place** — a JXL → JXL row that replaces its sources (mode 0/8 without
  a Destination, and a mode-2 row whose Destination is a folder inside its
  Source that already holds JXLs: the run puts them back on themselves) asks
  the in-place confirmation up front; unattended, refused.
- **Output folder names** — a mode 6/7 row's output folder name is checked
  as its script checks it at start (see the export columns), and a `jxl2jxl`
  mode-2 row whose Destination is its Source is refused (the recompressor
  refuses it).

**Run-time:** a row whose Source is not there (a drive not plugged in, a
renamed folder) is an error of that row: the other rows run, and the
manifest ends with an error. The same holds for a row whose script stops
with exit 2 (it refused its command line, or a safety check stopped it):
that row's error, and the next rows run; the cases the wrapper can foresee
are refused for the whole manifest before the first row (exit 2 of
`--run-preset`: nothing was started). Only a script that
was killed (no output for too long) or a Ctrl+C stops the list. An unattended
manifest with a failed row, or with a row cancelled by its script's own
question, ends with an error (exit 1 of `--run-preset`).

* * *

## Deleting originals from a manifest

A manifest containing **mode-8** rows is asked once whether to delete the
originals, and the answer applies to **every** row — deleting is a run-wide
setting, not a per-row one (mode 8 itself is a layout and deletes nothing),
and the question says so, naming the entry count and the other modes whose
originals go too. Answering yes then asks the same gates the `[D]` menu asks
for a single run:

- **round-trip verification** before each delete (TIFF→JXL only);
- whether to delete originals that were **already converted** (`SKIP`) — lossy
  directions charge a separate confirmation, default No;
- how an **existing output** is matched to the source about to replace it, when
  at least one row drops folder structure (`path` / `content` / `adopt` —
  TIFF→JXL only for `adopt`).

The `HHMM` token is still charged once, at execution time, and a dry run never
asks for it. Derivative (resize/sharpen) rows never delete: combined with a
delete answer the manifest is refused up front.

A preset saved with delete on is **refused unattended, in any mode** — that
confirmation is a typed token, and honouring it automatically would let a
scheduled task delete originals on its own.

* * *

## Reading the result

A manifest over a few folders can run for hours, and the per-folder totals
scroll away long before it ends. The run therefore closes with a block covering
everything:

```
===========================================================================
Manifest complete: 3 entries - 1 ok, 2 with failures, 0 cancelled
---------------------------------------------------------------------------
  #  mode folder                           OK    ovw   skip corrupt    err
  1  6    D:\2026\Salvador               2003      0      0       0      2
  2  6    E:\2026\Jericoacoara           3001      2      4       0      0
  3  6    F:\2026\Maceió beach            758      0      0       1      1
---------------------------------------------------------------------------
  TOTAL files                            5762      2      4       1      3
---------------------------------------------------------------------------
  Thumbnails excluded: 5762
---------------------------------------------------------------------------
  FAILURES (2):
    [1] D:\2026\Salvador\_EXPORT\IMG_0412.tif
        -> cjxl exit 1
    [1] D:\2026\Salvador\_EXPORT\IMG_0587.tif
        -> ICC profile rejected
---------------------------------------------------------------------------
  CORRUPT / UNREADABLE (1):
  These were NOT converted. The source files are damaged.
    [3] F:\2026\Maceió beach\_EXPORT\scan_099.tif
        -> no readable pages (corrupt or truncated TIFF)
===========================================================================
```

The first line counts **entries**; the table counts **files**. `OK` is every
file written, new or over an existing output; `ovw` is the part of `OK` that
replaced an existing output, so a run with `--overwrite` over a finished folder
reads the same number in both. The two failure sections are deliberately
separate:

| Section | Meaning |
|---------|---------|
| `FAILURES` | The conversion failed on that file; the run ends with exit 1. |
| `CORRUPT / UNREADABLE` | The source file is damaged and was not converted. It also counts in its row's `err` column and makes the run end with exit 1; it is listed apart because the input is what is broken, not the conversion. |

Both list the file **paths**, not just a count: a number still leaves you
opening per-entry logs to find out which photo broke.

An entry whose child crashed, was killed, or was cancelled shows `(no summary -
failed)` instead of zeros, so a dead child is never mistaken for a clean
folder.

Ctrl+C stops cleanly. The first press lets the running script finish its
files in progress and print its own summary; then the summary block above is
rendered (that entry marked `interrupted`, or `ok` when it had already
finished; the rest `not started`), no other row starts, and the wrapper exits
`130` — the accounting of what *did* complete survives the interruption. A
second press stops the running script now (it gets 15 s to clean up, a third
press ends it at once; that entry is then `cancelled`).

**`Logs/jxl_photo/<timestamp>.log`** holds the same block plus the untruncated
folder paths (the table shortens them to fit the terminal) and the complete
failure lists (the screen shows the first 15). Each entry still writes its own
detailed log under `Logs/jxl_tiff_encoder/` etc., and the block lists those
paths too.

* * *

## Manifest → preset → Task Scheduler (end to end)

1. **Create the CSV** (generated with `[P]`, or by hand) and prove it once
   interactively: menu `4` (Folder list), as a dry run first if you like.
2. **Save the run as a preset.** Back at the main menu, `3` Presets, then `[s]`
   saves the run you just did (the manifest's path, not a copy of its rows)
   under a name, for example `NIGHTLY SYNC`.
3. **Check it without the menu:**
   ```powershell
   py jxl_photo.py --list-presets
   py jxl_photo.py --run-preset "NIGHTLY SYNC" --dry-run
   ```
4. **Schedule it** with Task Scheduler, keeping the window open (`cmd /k`) so a
   night that failed is on your screen in the morning:
   [scheduling on Windows](automation.md#scheduling-on-windows),
   [run it now](automation.md#run-it-now),
   [keep the window open](automation.md#keep-the-window-open).
5. **Several manifests?** One manifest holds one direction (TIFF→JXL, JXL→JXL,
   JPEG→JXL, never mixed), so a library with several workflows has one preset
   per manifest, run in order from one `.cmd` file:
   [several presets in one run](automation.md#several-presets-in-one-run).

The scheduled run syncs by default (it converts again only what is newer);
`--overwrite` redoes everything and `--dry-run` simulates, and neither is ever
taken from the saved run. A preset that deletes sources is refused unattended,
in any mode. Exit codes: [automation.md](automation.md#exit-codes). Because
the CSV is re-read on every run, the scheduled job follows your Excel edits
with no change to the preset.

* * *

## Cheat sheet — what can be omitted

| Item | Omitted means |
|------|---------------|
| Header row | Tolerated only if the first row does not look like a header — but always write one |
| `Destination` cell | Falls back to `Source`; only modes 0/2 read it at all |
| `Mode` cell | Legacy auto-detection per folder (0, 6 or 7) |
| `Direction` cell | Tolerated per row; if *no* row fills it, the file is assumed to match the workflow, with a warning |
| Optional column (whole column) | The wizard's/run's answer applies to every row |
| Derivative cell empty | Option not applied on that row (clears the wizard's answer) |
| Export cell empty | Row keeps the run's marker/subfolder/output folder |
| `ExcludeFolders` cell empty | Row keeps the run's folder exclusions; a filled cell in this direction-restricted column overrides them (and `-` means "none" on that row) |
| `KeepFolders` cell empty | Row keeps the run's choice (normally: mode 2 writes flat) |
| BOM | Optional for reading; always written by the generator |
| Rows | Empty `Source` or a leading `#` = comment |

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

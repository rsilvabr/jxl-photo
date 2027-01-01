# jxl_photo.py — the wizard

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

*This page is about the menu and the scripts. Using the window? [Find by task](README.md#i-want-to) leads to its pages.*

`jxl_photo.py` is the menu that runs the four scripts for you. You pick a task (archive TIFFs, get them back, make copies, archive JPEGs, ...), a folder, where the outputs go and a quality; the last screen shows every option with its value and where that value came from, and runs the job. Nothing it does is out of reach of the scripts themselves: the review's `[c]` prints the exact command line.

In short: run `py jxl_photo.py`, press `1`, answer four questions (Enter takes the default), check the review, press `d` for a dry run or `r` to run. A job you like can be saved as a preset and run again from the menu or from a scheduled task. Deleting the originals is never a default: it is chosen with `[D]` in the mode step and confirmed with the current time.

Every setting and option of the scripts, with its default: [settings.md](settings.md). Where each mode writes: [modes.md](modes.md).

**On this page:** [Quick start](#quick-start) · [Main menu](#main-menu) · [New job](#new-job-menu-1) · [Repeat and presets](#repeat-last-job-and-presets) · [Folder lists](#running-a-list-of-folders-manifest) · [Maintenance](#maintenance-menus) · [Settings](#settings-menu-9) · [Status bar](#dependency-status-bar) · [Setup](#setup-the-tools-on-path-and-the-python-packages) · [Command line](#command-line) · [Logs](#logs)

## Quick start

```powershell
py jxl_photo.py
```

The wizard needs Python 3.9 or newer, the libjxl tools (`cjxl`, `djxl`, `jxlinfo`), ExifTool, and for TIFF jobs `tifffile`, `numpy` and `imagecodecs`; ImageMagick and Pillow for copies with another profile, size or sharpening. `rich` is optional: without it the wizard runs in plain text with the same questions. How to install and check them: [install.md](install.md), or `py jxl_photo.py setup` ([below](#setup-the-tools-on-path-and-the-python-packages)).

At start it checks the tools, then shows the main menu:

```
┌────────────────────────────────── jxl-photo 2.31.3 — tools found ─────────────────────────────────────────┐
│ [✓] cjxl/djxl | [✓] exiftool | [✓] magick | [✓] tifffile | [✓] imagecodecs | [✓] pillow | [✓] rich        │
└───────────────────────────────────────────────────────────────────────────────────────────────────────────┘
┌──────────────────────────────────────────────── Main Menu ────────────────────────────────────────────────┐
│     CONVERT                                                                                               │
│  1  New job: archive, restore, export, recompress...                                                      │
│  2  Repeat last job: Archive TIFFs as JXL masters, mode 6, 横浜 trip [final]                              │
│  3  Presets (1 saved)                                                                                     │
│  4  Folder list (manifest): run a CSV of folders                                                          │
│     MAINTAIN                                                                                              │
│  5  Renamed or moved folders: fix the masters' path records                                               │
│  6  JXLs from elsewhere or from long ago: camera data for IrfanView, small pictures                       │
│  7  JPEG archives (jbrd): audit, repair, EXIF for IrfanView                                               │
│  8  Reset the encoder's ICC test cache                                                                    │
│     SETTINGS                                                                                              │
│  9  Settings: wrapper defaults, script settings, reset, move                                              │
│  D  Dependencies and new releases: check again                                                            │
│  0  Exit                                                                                                  │
└───────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

A typical job:

```
1  New job
   Task     1  Archive TIFFs as JXL masters
   Folder   F:\Photos\2024
   Mode     7  below _EXPORT, one subfolder     ([A] analyses the folder and suggests one)
   Quality  3  d=0.1 — near-lossless            (Enter = your default distance)
   Review   every option, its value and where it came from;
            [d] runs it dry first and comes back, [r] runs it
```

Enter takes the value shown in brackets or parentheses. A yes/no question takes `y`, `yes`, `s` or `sim` for yes and `n`, `no`, `nao` or `não` for no; any other answer asks again.

* * *

## Main menu

| # | Option | What it does |
|---|---|---|
| `1` | New job | Task, folder, mode, quality, then [the review](#the-review-screen). [Below](#new-job-menu-1) |
| `2` | Repeat last job | Runs the last job again with its settings. It asks the folder (Enter = the same), sync or overwrite (Enter = sync) and dry run, every time. A folder-list job re-reads its CSV, so edits made since are taken; while the CSV is missing the entry says so and cannot be chosen |
| `3` | Presets | Saved jobs under a name. [Below](#repeat-last-job-and-presets) |
| `4` | Folder list (manifest) | A task, then a CSV with one folder per row. [Below](#running-a-list-of-folders-manifest) |
| `5` | Renamed or moved folders | Rewrites the path record of masters whose TIFF folder was renamed or moved. [Maintenance menus](#maintenance-menus) |
| `6` | JXLs from elsewhere or from long ago | Puts the camera data where IrfanView reads it; stores, renews or removes the small picture jxl-thumb shows. [Maintenance menus](#maintenance-menus) |
| `7` | JPEG archives (jbrd) | Audits and repairs lossless JPEG archives. [Maintenance menus](#maintenance-menus) |
| `8` | Reset the ICC test cache | The next lossy encode tests each colour profile again. [Maintenance menus](#maintenance-menus) |
| `9` | Settings | The wizard's defaults, the scripts' settings, reset, move the file. [Below](#settings-menu-9) |
| `D` | Dependencies | Looks for the tools again and asks GitHub about a new release; then offers the [setup](#setup-the-tools-on-path-and-the-python-packages) |
| `0` | Exit | |

Letters are taken in either case. The older letters still work: `R` = 5, `C` = 8, `S` = the script settings.

**A saved job is checked before it runs.** The settings file is plain JSON you can edit by hand, so a repeat or a preset checks every stored value first: the numbers (mode, workers, distance, ...), the named choices (bit depth, provenance, multi-page policy, compression, depth policy, ICC profile), which script the job runs (`last_origin_format`, `last_dest_format`), and that its conversion type belongs to a task of that direction. A value that does not fit is refused with the reason, and nothing starts; it is never replaced by a default nor passed to a script as a command line nobody typed. A preset saved by a newer version of the toolkit runs from its saved settings, with a warning that anything newer in it is ignored.

**The settings file.** It is read even when an editor saved it with a BOM. One that cannot be read is renamed `<file>.corrupt-<date>-<time>` before the wizard starts from the defaults, so nothing is written over it. Two wizard windows open at once keep each other's presets: each save reads the file again and changes only what that window changed.

* * *

## New job (menu 1)

A New job is six pages, always in this order: task, folder, mode, mode settings, quality, review. Nothing is saved or started before the review.

### Task

```
┌──────────── New job — what do you want to do? ─────────────┐
│  1  Archive TIFFs as JXL masters               TIFF → JXL  │
│  2  Restore TIFFs from JXL masters             JXL → TIFF  │
│  3  Make smaller or resized JXL copies         JXL → JXL   │
│  4  Export JPEGs for sharing (lossy)           JXL → JPEG  │
│  5  Export PNGs                                JXL → PNG   │
│  6  Archive JPEGs losslessly (bit-exact)       JPEG → JXL  │
│  7  Get the original JPEGs back (bit-exact)    JXL → JPEG  │
│  8  Re-encode JPEGs lossy                      JPEG → JXL  │
│  0  back                                                   │
└────────────────────────────────────────────────────────────┘
  At any question of a new job, < goes back one step.
```

| Task | Script | What it is for |
|---|---|---|
| Archive TIFFs as JXL masters | encoder | The masters, lossless or near-lossless, with the original profile and the marks the delete checks read. [Guide](guide_archive_tiffs.md) |
| Restore TIFFs from JXL masters | decoder | The TIFF back in its original profile, with an optional JPEG preview |
| Make smaller or resized JXL copies | recompressor | A lighter distance, or a copy with another profile, size or sharpening. [Guide](guide_copies.md) |
| Export JPEGs for sharing (lossy) | transcoder | Quality, colour conversion, resize, sharpening; the review can switch it to *auto* (the original JPEG when the JXL holds one, else lossy) |
| Export PNGs | transcoder | 8 or 16 bits; with no answer the PNG takes the master's depth |
| Archive JPEGs losslessly (bit-exact) | transcoder | 12 to 20 % smaller; the original JPEG comes back byte for byte. [Guide](guide_jpeg_archive.md) |
| Get the original JPEGs back (bit-exact) | transcoder | The bit-exact recovery; the review can switch it to *auto* |
| Re-encode JPEGs lossy | transcoder | A lossy JXL at a chosen distance |

A task this PC cannot run is shown with what it lacks (`needs tifffile`, `needs cjxl`) and refused.

**Make smaller or resized JXL copies** runs the recompressor. A request that cannot gain anything (the same or a lower distance than the file's recorded encode) becomes a verbatim copy or a skip, a file already recompressed lossy once is copied as it is (the review's "Recompressed before" row, `--on-regeneration`, starts at `copy`; set it to `convert` for another lossy generation), a re-encode that comes out larger keeps the original bytes, and a lossless JPEG archive (jbrd) is copied as it is. **Modes 0 and 8 replace the source JXLs in place** for this task: the mode list says so, the review's "Delete the sources" row says "REPLACES each source JXL in place (originals NOT kept)", the current time is asked before the run like a delete, and Auto Mode never recommends either mode. Every rule: [the recompressor](README_jxl_recompressor.md#how-it-decides-what-to-do-with-each-file).

### Folder

```
Folder with the files:
Folders to skip (names separated by ';', '-' = none; recursive modes only) (-):
```

One folder per job; for several folders in one session, use a [folder list](#running-a-list-of-folders-manifest). Surrounding quotes are taken off (Explorer's "Copy as path" works), and `%VAR%` and `~` are expanded; the same holds at every folder question of the wizard.

The second question comes only for TIFF → JXL and JXL → TIFF, the two scripts that take `--exclude-folders` (folder names, matched below the input folder: [Leaving folders out](modes.md#leaving-folders-out)). Enter keeps the last answer of the same task, or, before the first one, the script's setting `EXCLUDE_FOLDERS`; `-`, `none` or an empty answer means none, whatever the setting says. It is asked here, before the mode, so the file count the `[D]` panel shows is the count the script will take.

**A long count says where it is.** In modes 6 and 7, when the transcoder's `EXPORT_JPEG_FOLDER` was renamed, counting the files means comparing same-named JPEGs by their content. When that takes more than 3 s, a grey line every 3 s shows how far it is and the time left:
`Checking 24 name collision(s) of JPEG files in 'jpeg_back' (EXPORT_JPEG_FOLDER) by their content: 9/24, about 15 s left`, and a last line `24/24, done in 24 s`. The same line appears while a folder list is checked for collisions. A shorter check prints nothing.

### Going back one step (`<`)

In a New job (menu 1, and menu 4's folder list), typing `<` alone at any question goes back one step. A job is made of pages: task → folder → mode → mode settings → quality → review. `<` at the first question of a page goes back to the previous page that asked something; `<` at a later question of a page starts that page again.

| Page | Its questions | `<` at its first question | `<` at a later one |
|---|---|---|---|
| Task | the task | back to the main menu (like `0`) | — |
| Folder | the folder, the folders to skip | the task | the folder again |
| Mode | the mode list and all it leads to: `[?]`, Auto Mode, `[M]`, `[D]` and its questions, a folder list's questions | the folder (menu 4: the task) | the mode list again, with nothing of `[D]`, Auto Mode or the folder list kept |
| Mode settings | marker, mode-7 subfolder, output folder name, mode-2 destination | the mode list | the first mode setting again |
| Quality | the quality, your distance | the previous page that asked something | the quality again |
| Review | the review's own prompt | the previous page that asked something (`[b]` still goes to the mode list) | inside a row, `[x]` or `[s]`: that question is cancelled and nothing changes; on the `[a]` screen, the options already changed stay changed, the one being asked stays as it was |

- Going back never remembers what was typed further on: the pages after it are asked again with their usual defaults, and nothing of the abandoned path (a `[D]`, a mode, an answer) reaches the job.
- `<` inside `[D]` goes back to the mode list, never one question back: its answers depend on each other and two of them are confirmations.
- A folder list written by Auto Mode's `[P]` stays on disk: it was asked for.
- Outside a New job (the main menu, *Repeat last job*, presets, menus 5–9, `setup`) `<` is refused with one line and the question is asked again. While a job runs it is never a yes: at the HHMM time it is a wrong token, and at "delete already-converted originals anyway?" the question comes back.
- Only a bare `<` goes back (`<old>` is an answer, and spaces around it do not count). An answer that is only `<` cannot be typed in the wizard; a setting or a flag with that value goes in the settings file or on the command line.

### Mode

```
   Key   Mode                                  What it does
     A   Auto Mode                             analyses the folder and recommends a mode
     0   In-place                              TIFF and JXL side by side in the same folder
     1   Subfolder                             Creates a 'converted_jxl' subfolder
     2   Flat → one output folder              Every file from every subfolder in one folder (recursive)
     3   Recursive subfolders                  Creates 'JXL_16bits' in each subfolder
     4   Folder rename (suffix swap)           Replaces TIFF with JXL in the folder name
     5   Sibling folder                        Creates a sibling folder next to each source folder
     6   Marker _EXPORT (full)                 ONLY the files INSIDE folders matching '_EXPORT' — nothing outside
     7   Marker _EXPORT (one subfolder)        Like mode 6, but only one subfolder of the marker (asked next; empty = all = mode 6)
     8   In-place recursive                    JXL next to each source file, all subfolders (originals kept — use [D] to delete)
     M   Folder list                           run a manifest CSV made before
     D   Convert and DELETE the originals ⚠️   pick a layout above, then the sources are removed once each output is written and verified
     ?   Details                               each mode explained, with examples
```

The folder names in the list are the task's script's (Settings, menu 9 → 2 changes them); the export marker is the wizard's own (menu 9 → 1). What each mode reads and writes, the modes 6/7 rules and what two files on one output do: [modes.md](modes.md). Auto Mode (`A`) counts what the folder holds, recommends a mode and shows where the outputs would go; `[P]` there writes a folder-list CSV of the folder: [Auto Mode](modes.md#auto-mode).

### `[D]` — convert, verify, then delete the originals

Deleting is not a layout, so it is not a mode: `[D]` asks for a layout (`0`–`8`) and arms the delete with it, which on the command line is `--mode 3 --delete-source`. Mode 8 alone keeps your files.

What `[D]` asks, in order:

1. a plain yes/no (default no), so a mistyped `D` costs nothing;
2. the layout;
3. the consequence, with the count: "N TIFF file(s) under `<folder>` will be converted to JXL in `<_EXPORT>/16B_JXL/`, and then DELETED from where they are now. Is that what you want?" This is the one that catches a wrong folder;
4. the pixel check, where the script has one: for TIFF → JXL (the encoder's `VERIFY_ROUNDTRIP`, default `True`) and JXL → JXL (the recompressor's, default `True`) `[D]` says each output is decoded and compared with its source before the source goes, and asks nothing. With that setting off in the script, it asks;
5. **also delete originals that were already converted?** (default: your last answer for that task, else no). Without it, a source whose output exists from an earlier run is reported as SKIP and kept, so an archive stopped between the encode and the delete could never be finished. With it, such a source is deleted only when its output is checked, and for lossless runs proven identical. On a lossy direction this asks a second, separate confirmation (default no): there the output can only be tied to its source by the provenance mark, which names the file, not its pixels;
6. in the modes that drop folder structure (2, 4, 5, 6, 7), **how an existing output is matched to its source**: `path` (the recorded location; instant), `content` (also accepts the same bytes, for folders moved since; reads every source) or, TIFF → JXL only, `adopt` (for an archive made before the marks existed: each unmarked output is checked against its TIFF, then stamped; one more question, "Verify each one before adopting?", default yes). Enter takes your last answer for that task, else the script's `PROVENANCE_CHECK` (default: `path`). A mismatch always keeps the source.

What each direction checks before it deletes, and what it never deletes: [What each conversion proves before it deletes](guide_delete_safely.md#what-each-conversion-proves-before-it-deletes). Two inputs that would land on one output stop the run before anything is written.

**The current time (HHMM).** A run that deletes, and a JXL → JXL run in place, asks for the current time as four digits before it starts; a dry run never does. The red line above the question says what this task deletes, and when:

| Task | The confirmation says |
|---|---|
| Archive TIFFs | the original TIFFs are deleted, each once its JXL master is written and verified |
| Restore TIFFs | the source JXL masters are deleted, each once its TIFF is written and verified (JPEG archives are kept) |
| JXL copies | the source JXLs are deleted, each once its recompressed JXL is written and verified |
| Archive JPEGs losslessly | the original JPEGs are deleted, each once its JXL is proven to rebuild it bit for bit |
| Re-encode JPEGs lossy | the original JPEGs are deleted, each once its lossy JXL is written (the JXL does not rebuild the JPEG) |
| Get the original JPEGs back | the JXL archives are deleted, each once its original JPEG is rebuilt bit for bit; in *auto*, only those, the JXLs converted lossy are kept |
| Export PNGs (16-bit) | the source JXLs are deleted, each once its 16-bit PNG is written and verified |

A folder list adds "(in every manifest row that deletes)". Before the token of a TIFF → JXL job, the wizard also says which TIFFs the encoder will keep because this run encodes them above its `MASTER_MAX_DISTANCE` (default `0.1`): [the limit](README_jxl_tiff_encoder.md#a-jxl-above-distance-01-does-not-replace-its-tiff-master_max_distance). A JPEG export or an 8-bit PNG never deletes its JXL, and the wizard refuses such a job before the token.

**A delete you did not choose with `[D]` is still a delete.** `--delete-source` typed in the expert flags, or `DELETE_SOURCE = True` at the top of the script, counts the same for every check before the token: the review says "(set in the script)", the HHMM is asked, and a scheduled preset is refused. Next to such a delete, `--no-overwrite-guard`, a copy with another profile, size or sharpening, or any option that never goes with a delete refuses the job before the token. A `--delete-skipped` on a lossy direction asks the same second confirmation as `[D]`, and a "no" there refuses the job.

### Mode settings

- **Modes 6/7:** the export marker (default: the wizard's, `_EXPORT`), then for mode 7 the subfolder inside it (empty = all subfolders, the same as mode 6).
- **Modes 6/7, for a task that writes JXL, JPEG or PNG under the marker:** the output folder name under it (Enter = the last one of the same task, else the script's: `16B_JXL` for masters, `16B_JXL_small` for JXL copies). This is how one preset writes masters to `_EXPORT/16B_JXL` and another writes copies to `_EXPORT/16B_JXL_sRGB`. The script checks the name (one plain folder name, not the marker, not the input subfolder) and stops with exit 2 and the reason when it cannot use it.
- **Mode 2:** the output folder (Enter = `output` next to the input folder). *Keep the subfolders*, among all options (`[a]` in the review), writes the same folders there instead of one.

### Quality

Archiving TIFFs shows a list with the typical size of each distance at 45, 24 and 12 MP:

```
┌────────────────────────────────────── Quality ──────────────────────────────────────┐
│                                               JXL size from a 16-bit TIFF (typical) │
│                                                              45 MP   24 MP   12 MP  │
│  1  d=0    — lossless                                       173 MB   89 MB   43 MB  │
│  2  d=0.05 — finest lossy available                          42 MB   21 MB  9.9 MB  │
│  3  d=0.1  — near-lossless (recommended)                     31 MB   15 MB  7.2 MB  │
│  4  d=0.5  — high-quality lossy (headroom for later edits)   11 MB  4.9 MB  2.4 MB  │
│  5  d=0.7  — visually lossless (keeps the grain texture)    7.8 MB  3.7 MB  1.7 MB  │
│  6  d=1    — visually lossless (JPEG XL's definition)       5.5 MB  2.7 MB  1.2 MB  │
│  7  your distance (0-25) — shows every distance's size                              │
└─────────────────────────────────────────────────────────────────────────────────────┘
  A photo can be half or twice these, depending on its detail and noise.
  From an 8-bit TIFF: lossless is 43 / 21 / 10 MB (about the size of d=0.05), lossy about the same as above.
```

**Enter takes the distance chosen in Settings (menu 9 → 1); when none was chosen there, it is the encoder's own `CJXL_DISTANCE` (default `0.1`).** "Your distance" first shows every distance from 0 to 25 with its size, then asks the number, starting from the last one used for this task. Below the list, a note says when film scans or 8-bit TIFFs get another distance in this run (lossless, by default: the encoder's `SCAN_DISTANCE` and `EIGHT_BIT_DISTANCE`); the review has a row for each.

The other tasks:

- **JXL copies:** the same kind of list for copies: d=0.5, 0.7 and 1, then d=2 (about quality 79: phones, sharing), d=3 (about quality 68: web and social media) and d=5 (about quality 46: screens only). Enter = the recompressor's `CJXL_DISTANCE` (default `1.0`). Nothing above 5 in the list: from d=10 libjxl halves the resolution by itself, so a smaller copy is better made with a resize.
- **Re-encode JPEGs lossy:** a distance (Enter: `0.5`, the wizard's own; the transcoder has no distance setting).
- **Export JPEGs:** a quality, 1–100 (Enter = the transcoder's `JPEG_DEFAULT_QUALITY`, default `95`, unless chosen in Settings).
- The other tasks ask nothing here.

The effort works the same way: the one chosen in Settings, else the script's `CJXL_EFFORT` (default `7`). A value you never chose follows the script's setting when you change it there (menu 9 → 2).

### The review screen

Every job ends on one screen:

```
┌────────────────────────────────── Review — Archive TIFFs as JXL masters ──────────────────────────────────┐
│ Folder    F:\Photos\2024\横浜 trip [final]                                                                │
│ Mode      6 — Marker _EXPORT (full)                                                                       │
│ Multi-page TIFFs: split — one JXL per page (thumbnail pages kept, except Capture One previews)            │
│                                                                                                           │
│    #   Option               Value                                      From                               │
│  ───────────────────────────────────────────────────────────────────────────────                          │
│    1   Distance             0.1 — near-lossless                        you                                │
│    2   Film scans           0 — lossless                               script                             │
│    3   8-bit TIFFs          lossless up to d=0.1, then the Distance    script                             │
│    4   Effort               7                                          last job                           │
│    5   Existing outputs     sync (only newer)                          default                            │
│    6   Delete the sources   no — to delete, go back [b] and pick [D]   fixed                              │
│    7   Workers              8                                          last job                           │
│    8   Staging folder       system default                             settings                           │
│    9   PNG in RAM           yes                                        script                             │
│   10   Overwrite guard      on                                         script                             │
│   11   D50 patch            off                                        script                             │
│                                                                                                           │
│ · Film scans: scanner software, an IR page, or a TIFF without camera EXIF.                                │
│ · From: you · last job · settings (menu 9 → 1) · script (its own setting) · default (the wizard's) ·      │
│ fixed (the mode step)                                                                                     │
└───────────────────────────────────────────────────────────────────────────────────────────────────────────┘
Change  [1-11] edit an option listed above   [a] show all options   [/text] search options
See     [c] command line   [x] expert flags
Run     [r] RUN   [d] dry run first   [s] save as preset
Leave   [<] previous step   [b] back to the mode step   [q] cancel
```

- **The rows** are the essential options of the task: distance or quality, effort, workers, staging, existing outputs (sync or overwrite all), the overwrite guard, and what belongs to the direction (film scans and 8-bit TIFFs, PNG in RAM and the D50 patch for TIFF → JXL; the recompressor's policies and the copy's profile, size and sharpening; JPEG quality, sRGB conversion, PNG depth; TIFF compression, depth, preview and decode mode). A number changes one. A job started with `[r]` at once runs what Enter at every question gives.
- **The From column:** `you` (changed in this job), `last job` (the last job of the same task), `settings` (menu 9 → 1), `script` (the script's own setting, or the value menu 9 → 2 gave it), `default` (the wizard's), `fixed` (decided in the mode step). The `[D]` answers start from the last job of the task that used `[D]`; a `[D]` left after a dry run leaves nothing behind. The staging folder, the workers, the folder and its exclusions are the last job's whatever its task: they describe the PC and the library.
- **Imperfect photos** (archiving TIFFs, JPEGs or PNGs as JXL): what to do with a photo that does not become a perfect JXL. *Only the perfect ones* (the default) lists the rest; *Complete destination* sends the original into the JXL's folder when part of the picture is left out or there is no JXL; *Everything matters* also when only metadata is left out. Copied: the source stays. With `[D]` in a TIFF job the row then asks `[c]` copy (the default) or `[m]` move: copied into the JXL's folder, compared byte for byte, then the source deleted (`--move-originals`); the review, the list before the run and the time confirmation say `MOVED`, and the summary adds `SOURCES MOVED`. An old preset copies; typed in the expert flags, `--move-originals` is refused and points to this row. Fixed to "listed" in place and in modes 3 and 4. Saved with the job and its preset; a folder list asks it once for every row. [The complete destination](guide_complete_destination.md).
- **Undated photos** (only in a run that deletes): what to do when an existing output is not [proven to hold the new file's photo](behavior_and_limitations.md#what-proves-that-an-output-is-this-photos) and no camera wrote the capture time of both, as with scans. *Refuse* (the default) writes nothing and keeps both files; *Replace* writes over the older photo's output, which is lost, and names it in the log. Two different capture times are refused with either. Saved with the job and its preset, never carried to the next new job; an old preset refuses. Not shown on the lossless JPEG route (its checksum decides) nor for JPEGs made from a JXL (they never delete it). [The rule](behavior_and_limitations.md#another-photo-of-the-same-name).
- **What is not offered says why:** no copy with another profile, size or sharpening in place (modes 0/8) or with `[D]`, because such a copy never deletes its source.
- **`[a]` all options, `[/text]` search:** every option the job's script takes for this direction, grouped (existing outputs, deletion, multi-page, colour, metadata, copies, files, performance), with its value and its flag. A choice made of numbers is typed as the number (`1` = `--buffering 1`, `-` = the script's value). The delete rules are shown but chosen with `[D]`. An option that relaxes a safety check (`--allow-incomplete-groups`) asks first. Options that cannot go together are refused here and again before the run: `--restamp-then-sync` never with a delete or Overwrite, `--allow-incomplete-groups` only with a delete. What you set is listed on the review (`Options: --buffering 1, --scan-scope raw`) and saved with the job and its presets.
- **`[c]`** prints the exact command line the run will start (a folder list prints each row's when it runs).
- **`[x]` expert flags** are added last, so they win. They are checked against the script's own command line at once: a typo, another script's flag, a value outside its choices, a `--mode` (the mode is chosen in the mode step), a word without `--` (the script would take it as its output folder) and a maintenance switch (`--restamp-moved`, `--refresh-explorer-thumbnails`, `--repair-jbrd`, `--clear-icc-cache`: menus 5–8) are refused with the reason. A quoted value keeps its spaces (`--staging="D:\my temp"`). A recompressor policy set to `ask` (`--on-downgrade`, `--on-regeneration`, `--on-unknown`, `--on-scan`) is refused: under the wizard nobody can answer. Before the HHMM the whole command line is also parsed by the script, so a value it refuses stops the job with the script's own words.
- **`[d]`** runs the job as a dry run and comes back to the review; **`[r]`** runs it. Both save it as the last job. **`[s]`** saves it as a preset (and as the last job) without running it. **`[<]`** goes back to the previous page, **`[b]`** to the mode step (for `[D]`, another mode or a folder list), **`[q]`** cancels.

**Heavy settings and `--buffering 1`.** At effort 7 with distance 3 or more, effort 8–9 above distance 0.5, and effort 10, cjxl encodes the whole image at once and needs several times the memory, so the run lowers its workers. `--buffering 1` (on the `[a]` screen) keeps such a setting on the light path, saved with the preset: [Streaming vs whole-image](README_jxl_recompressor.md#streaming-vs-whole-image-what---buffering-1-costs-measured), [the whole-image threshold](README_jxl_tiff_encoder.md#exception-the-whole-image-threshold).

**Ctrl+C while a job runs.** The first press lets the script finish the files in progress and print its summary, then the wizard ends (`Cancelled (Ctrl+C).`, exit 130); no source is deleted after it. A second press stops the script now: it ends the programs it started, and the wizard ends what is left after 15 s. A third press ends it at once. The codecs and ExifTool do not receive the press themselves, so the files in progress really finish after the first one. Ctrl+Break, or closing the window, stops everything at once. More: [stopping a run](guide_delete_safely.md#stopping-a-run).

* * *

## Repeat last job and presets

**Repeat last job** (menu 2) shows the last job, then asks the folder (Enter = the same), existing outputs (`1` overwrite all, `2` sync; Enter = sync), "Run it as a dry run only?" (default no) and "Run this job?". A folder-list job skips the folder question and reads its CSV again.

**Presets** (menu 3) keep several jobs side by side, each under its own name:

```
┌───────────────────────────────────────── Presets ─────────────────────────────────────────┐
│   #   Name           Job                                                    Saved         │
│   1   NIGHTLY SYNC   Archive TIFFs as JXL masters · mode 6 · workers 8 ·    2026-12-01    │
│                      d=0.05 · F:\Photos                                                   │
│   2   PHONE COPIES   Make smaller or resized JXL copies · mode 6 · ...      2026-11-28    │
└───────────────────────────────────────────────────────────────────────────────────────────┘
Run    [1-2] run a preset
Save   [s] save the last job as a preset
Leave  [d] delete a preset   [b] back
```

- `[s]` saves whatever ran last (a folder list included) under a name, so later jobs no longer change it; `[s]` on a review does the same without running.
- A number runs the preset through the same questions as *Repeat last job*: sync or overwrite and dry run are asked every time, never taken from the stored job.
- Presets live in the wizard's settings file ([Settings file location](#settings-file-location)).
- A job saves what it ran: its export marker, its options, and none of what an earlier job had answered. A `--no-adopt-scan` answered in `[D]` is for that run only, never saved.

### Running a preset unattended (Task Scheduler / cron)

```powershell
py jxl_photo.py --run-preset "NIGHTLY SYNC"
```

runs a preset with no menu and no question and exits: `0` it ran, `1` something failed, `2` refused before anything was started (no preset has that name, or the preset cannot run: the reason is printed). `--dry-run` and `--overwrite` go with it; `--list-presets` lists the names. A preset that deletes or replaces in place is refused unattended. Scheduling, batch files of several presets and the exit codes: [Run a preset without the menu](automation.md#run-a-preset-without-the-menu).

#### Keep the window open — or a failed run goes unseen

A scheduled run has nobody watching. Start it with `cmd /k`, not `cmd /c`: the window stays open after the run with its summary and every error, so a failure is in front of you the next morning instead of buried in a log. How, and what to know about it: [Keep the window open](automation.md#keep-the-window-open).

* * *

## Running a list of folders (manifest)

A manifest is a CSV with one folder per row, each row run as its own job:

```csv
Source,Destination,Mode,Direction
F:\Photos\2024,,3,tiff2jxl
F:\Photos\2025,,3,tiff2jxl
F:\Photos\2026,,3,tiff2jxl
```

Menu 4 asks the task, then lists the `manifest_*.csv` files in `manifests\` next to `jxl_photo.py` (Auto Mode's `[P]` writes one there; `[M]` in the mode step of a New job picks one too), then goes to the review. The options of the review apply to every row; the CSV carries what differs per folder, with optional columns for copies, export folders and exclusions.

Each row is a separate script run, so one failed folder does not stop the others; an unattended folder list with a failed row ends with exit 1. Before anything runs, the wizard refuses the whole list when two rows would write the same output, or one row's output is another row's source (exit 2 of `--run-preset`: nothing was started): a script sees only its own row, so that check lives here. A list with deleting rows asks once, and the HHMM is asked when it runs.

Save it from Excel as **CSV UTF-8 (comma delimited)**; a plain CSV is refused rather than read with a guessed encoding. Every column, the checks, deleting from a list and recipes: [README_manifest.md](README_manifest.md).

* * *

## Maintenance menus

Menus 5 to 8 fix or refresh files that already exist. Each starts with a short explanation, and 5, 6 and 7 run a dry run first by default.

**5 — Renamed or moved folders.** Each master records the path of the TIFF it was made from; after the folder was renamed or moved, the overwrite guard refuses to re-encode those masters. This rewrites the record of every master whose TIFF is unchanged: nothing is re-encoded, file dates are kept, and masters whose TIFF changed are listed and left alone. It asks the TIFF folder (the renamed one, or above it), the mode the masters were written with (Enter = the last TIFF job's mode, else 8), for modes 0/2 the masters' folder, for mode 7 the export subfolder, for modes 6/7 the masters' folder below the marker (Enter = the encoder's `EXPORT_JXL_FOLDER`), then "Dry run first?" (default yes) and, after it, "Rewrite the records the dry run listed (answer n if it said 0 would be rewritten)?" (default no). It runs `jxl_tiff_encoder.py <folder> --mode N --restamp-moved`. [Renamed folders and the overwrite guard](behavior_and_limitations.md#renamed-folders-and-the-overwrite-guard).

**6 — JXLs from elsewhere or from long ago.** Many programs write the camera data of a JXL where IrfanView does not look; this puts it where IrfanView reads it. It can also store, renew or remove the small sRGB JPEG that [jxl-thumb](https://github.com/rsilvabr/jxl-thumb) shows in Windows Explorer. Nothing is re-encoded, each file keeps its modified date (a sync is not fooled), and lossless JPEG archives (jbrd) are never touched: they have menu 7. It asks the folder, "Include subfolders?" (default yes), what to do (`1` camera data only; `2` small pictures too: lossless files, every file when jxl-thumb is installed; `3` remove the small pictures) and "Dry run first (only list what would change)?" (default yes). It runs `jxl_recompressor.py --refresh-explorer-thumbnails`: [details](README_jxl_recompressor.md#explorer-thumbnails-for-existing-files---refresh-explorer-thumbnails).

**7 — JPEG archives (jbrd).** Audits lossless JPEG → JXL archives under a folder, or one `.jxl`, and repairs those that can no longer rebuild their JPEG (v2.0.0 to v2.0.3 wrote marks that break it) and those whose EXIF IrfanView cannot read (files written before v2.19.2). Every repair works on a copy and replaces a file only when the copy rebuilds the same JPEG; the cautious route is still to run it on a copy of the folder first. An archive with a `checksums.md5` line is OK only when it rebuilds the JPEG that line names. "Audit only (dry run, nothing written)?" defaults to yes. It runs `jxl_jpeg_transcoder.py <folder> --repair-jbrd`: [details](README_jxl_jpeg_transcoder.md#repairing-broken-jpeg-reconstruction---repair-jbrd).

**8 — Reset the ICC test cache.** The encoder remembers, per profile and cjxl version, whether a colour profile survives a lossy encode. Clearing it makes the next lossy run test each profile again, after a libjxl update or to check a profile again. "Clear the cache now?" defaults to no; it runs `jxl_tiff_encoder.py --clear-icc-cache`. [Scanner profiles and the cautious ICC test](design_notes.md#scanner-profiles-and-the-cautious-icc-test).

* * *

## Settings (menu 9)

```
┌───────────────────────── Settings ──────────────────────────┐
│  1  Wrapper defaults (workers, staging, marker, distance…)  │
│  2  Script settings (the four scripts' own defaults)        │
│  3  Reset all settings                                      │
│  4  Move the settings file                                  │
│  0  Back                                                    │
└─────────────────────────────────────────────────────────────┘
```

Which settings make a run faster, and what turning a check off costs: [speed and checks](speed_and_checks.md).

### Wrapper defaults (menu 9 → 1)

```
┌───────────────────────────────────────────── Wizard defaults ─────────────────────────────────────────────┐
│   Setting                   Now                                                                           │
│   Staging folder            system default                                                                │
│   Workers                   4  (last run used 8 — editing this adopts the new value)                      │
│   JPEG quality              95 (the script's)                                                             │
│   Effort                    7 (the script's)                                                              │
│   Distance for TIFF → JXL   0.1 (the script's)                                                            │
│   Export marker             _EXPORT                                                                       │
│   Recommend jxl-thumb       yes                                                                           │
│   Check for new releases    yes                                                                           │
│ · Enter keeps a value. These are the wizard's own defaults; the scripts' settings are under Settings → 2. │
└───────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

Each is then asked in turn; Enter keeps it.

- **Staging folder:** a fast disk where outputs are written before they move to their folder (default: none). Quotes are taken off, `%VAR%` and `~` expanded, and a folder that cannot be used is refused here, keeping the old value. A new one is the next job's too.
- **Workers** (default: `4`).
- **JPEG quality, effort, distance for TIFF → JXL:** shown as "(the script's)" while they are the scripts' own settings (`JPEG_DEFAULT_QUALITY`, `CJXL_EFFORT`, the encoder's `CJXL_DISTANCE`). Only a value you type is saved, and it stays yours even when it equals the script's. The distance is what Enter picks in the quality list of *Archive TIFFs*; a value not in the list (`0.2`) is offered as "your distance". It is the next distance of *Repeat last job* only when that job archived TIFFs.
- **Export marker** for modes 6 and 7 (default: `_EXPORT`). A mode-6/7 job saves the marker it ran with, so its preset keeps it when you change this later.
- **Recommend jxl-thumb (Explorer thumbnails) at start?** (default: yes): the [thumbnail tip](#explorer-thumbnail-tip-windows). Asked on Windows.
- **Check once a day whether a new release is out?** (default: yes): the [release notice](#new-release-notice).

"(last run used 8 — editing this adopts the new value)" means the last job used another value: changing it here changes the next run too, *Repeat last job* included.

The file also holds `child_idle_timeout_minutes` (default `60`, at least `5`): how long a script may print nothing before the wizard stops it as hung ("No output for N min"). The scripts print a line per finished file and, while planning, one per slow ExifTool batch; raise it only for a single file slower than that. It is set in the file only, with the wizard closed. All the wizard's settings: [The wizard's own settings](settings.md#the-wizards-own-settings).

### Script settings (menu 9, option 2)

Changes the settings at the top of the four scripts without editing the `.py` files: pick a script, then a setting (`/text` filters the list), type the new value; `-` puts back the script's own. The list shows each setting's value, where it comes from (`script` or `overlay`) and the script's comment under it:

```
Script settings (the scripts' own defaults, without editing them)
File: C:\Users\me\.jxl_script_settings.json
┌─────────────────────────────────── TIFF → JXL (encoder) — its settings ───────────────────────────────────┐
│    #   Setting                          Value                                                    From     │
│    1   CJXL_EFFORT                      7                                                        script   │
│    2   CJXL_DISTANCE                    0.1                                                      script   │
│    3   CJXL_BUFFERING                   (none)                                                   script   │
│   ...                                                                                                     │
└───────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

The values go to a JSON file every script reads when it starts, and each script checks them again. A change applies to the next run of that script. A job started from the wizard still sends its own workers and export marker; the effort, the JPEG quality and the TIFF → JXL distance are the script's unless chosen in menu 9 → 1 or on the job's review. Deleting, confirmations, guards and verification are never taken from the file: a delete set at the top of a script counts as a delete here and is confirmed per run. Where the file is looked for, its format and the list of settings it never takes: [Three ways to change a setting](settings.md#three-ways-to-change-a-setting) and [Safety settings](settings.md#safety-settings).

### Reset and move (menu 9 → 3, 4)

**3 — Reset all settings** says what goes: every saved setting, N presets and the memory of the last jobs. It keeps a copy of the file as `<file>.bak` (nothing is erased when the copy fails), asks "Erase all settings?" (default no), then starts from the defaults. **4 — Move the settings file** moves it between the two places below.

### Settings file location

The wizard's settings, presets and last jobs are in `.jxl_tools_config.json`:

- next to `jxl_photo.py`, when a file of that name is there (a portable install);
- else in your user folder (`%USERPROFILE%` on Windows).

* * *

## Dependency status bar

The bar at the top says which tools the wizard found (`[✓]` or `[✗]`), and its title the version:

| Item | Needed for |
|---|---|
| `cjxl/djxl` | Every JXL encode and decode. Shown as a warning when `jxlinfo`, which ships beside them, is missing |
| `exiftool` | Metadata, and the marks the checks read (12.71 or newer; setup says OLD below it) |
| `magick` | ImageMagick: colour conversion, resize and sharpening of copies |
| `tifffile` | TIFF jobs |
| `imagecodecs` | LZW/ZIP-compressed TIFFs, and the round-trip check |
| `pillow` | The JPEG preview in a decoded TIFF, copies |
| `rich` | The coloured screens; without it the wizard runs in plain text |

`D` in the main menu looks again, asks GitHub about a new release, then asks "Fix or change the tools on PATH and the Python packages (setup)?" (default no): yes opens the [setup](#setup-the-tools-on-path-and-the-python-packages), and the bar is checked again when it ends. A tool chosen in the setup is what the bar and every job then use. When a chosen one is gone, the wizard says so at its start and offers the setup; without it, it ends (exit code 2). At start the wizard also warns, without stopping, when a script in its folder carries another version than itself (a file forgotten in an update): copy all the scripts of one release together.

### Explorer thumbnail tip (Windows)

Windows Explorer shows no thumbnail for a JXL unless a thumbnail handler for `.jxl` is installed ([jxl-thumb](https://github.com/rsilvabr/jxl-thumb), or Microsoft's JPEG XL extension). When there is none, the menu prints one line under the bar, with the jxl-thumb link and "(Hide this tip: 9 - Settings, then 1.)". It is never a question, it goes away once any handler is installed, and it never appears in `--run-preset` or `--list-presets` runs. The check is one registry read; nothing is installed. The environment variable `JXLPHOTO_THUMBNAIL_TIP` replaces the text, and an empty value turns it off.

### New release notice

When the menu starts, it asks GitHub whether a newer release is out, at most once a day, with a 3-second limit; without a network it says nothing and the next run asks again. The menu waits half a second at most: the answer is kept in the settings file as soon as it arrives, so the next start shows it at once with its date. A newer release adds a line at the top (`A new release is out: ...`) and a `U` entry that opens its page; nothing is downloaded or installed. Test releases are ignored. When jxl-thumb is installed, the same daily question compares its version with the latest one, and `T` opens its releases page. `--run-preset` and `--list-presets` never ask. It is one anonymous request to `api.github.com/repos/rsilvabr/jxl-photo/releases/latest` (the Windows program also asks for `jxl-photo-exe`: a release of the scripts is no news for it until its program is out). Turn it off in menu 9 → 1, with `"check_for_updates": false` in the settings file, or with the environment variable `JXLPHOTO_NO_UPDATE_CHECK` set to any non-empty value.

* * *

## Setup: the tools on PATH and the Python packages

```powershell
python jxl_photo.py setup            # report, then fix / switch / download
python jxl_photo.py setup --check    # report only
```

The setup shows which copy of the libjxl tools, ExifTool and ImageMagick a program started now would run (folder, version, user or system PATH), the Python packages, and every problem it finds with its fix. It also keeps which copy jxl-photo itself runs, before the PATH ([which programs jxl-photo runs](install.md#which-programs-jxl-photo-runs)). It writes your user PATH only when you ask for it, each change shown, asked and backed up first; `[z]` undoes the last change of the PATH. The Windows program has it too (`jxl-photo.exe setup`), without the Python packages. Step by step: [install.md](install.md#the-easy-way-python-jxl_photopy-setup).

| Flag | What it does |
|---|---|
| `--check` | Report only: asks nothing, writes nothing. Exit 0, or 1 when a finding is an ERROR |
| `--tools-dir DIR` | Where the tested downloads go (default: `%LOCALAPPDATA%\jxl-photo\tools`) |
| `--json`, `--do ACTION`, `--program NAME`, `--value TEXT` | For other programs: [the setup for programs](automation.md#the-setup-for-programs) |
| `--apply-system-path FILE` | Internal: used by the setup's own elevated step |
| `--sha256 HEX` | Internal: used by the setup's own elevated step |

* * *

## Command line

| Flag | What it does |
|---|---|
| (none) | The menu |
| `--version` | Prints `jxl-photo X.Y.Z` and exits |
| `--recheck` | Looks for the tools again and refreshes the status bar (after installing or moving one) |
| `--list-presets` | Lists the saved presets and what each does, and exits. Read-only; works with no codecs installed |
| `--run-preset NAME` | Runs a preset with no menu and no question, and exits ([above](#running-a-preset-unattended-task-scheduler--cron)) |
| `--dry-run` | With `--run-preset`: a simulation (default: off) |
| `--overwrite` | With `--run-preset`: redo every output (default: sync, only what is newer) |
| `--new-export-yes N` | With `--run-preset`, typed by hand: N JPEGs were exported again, as an earlier run said, and their JXLs may be replaced at once ([the rule](behavior_and_limitations.md#a-jpeg-exported-again)) |

`--dry-run` and `--overwrite` without `--run-preset` are refused (exit 2), never ignored. The setup flags are in the [setup](#setup-the-tools-on-path-and-the-python-packages) table.

**One script through the wizard's file.** `jxl_photo.py encode|decode|recompress|transcode ARGS` runs `jxl_tiff_encoder.py`, `jxl_tiff_decoder.py`, `jxl_recompressor.py` or `jxl_jpeg_transcoder.py` with `ARGS`, exactly as if started directly: the same options, output and exit code. `jxl_photo.py encode -h` lists that script's options. `jxl_photo.py setup` is the setup above.

```powershell
py jxl_photo.py encode "F:\Photos\2024" --mode 7
py jxl_photo.py recompress "F:\Photos\Archive" --mode 1 --distance 1.0 --dry-run
```

Flags are written in full: a shortened one (the first letters of `--workers`) stops with "unrecognized arguments". More: [Scripts as subcommands](automation.md#scripts-as-subcommands).

* * *

## Logs

Each script writes its own log, `Logs\<script name>\YYYYMMDD_HHMMSS_<pid>.log` next to the scripts, with the console's lines plus the `DEBUG` ones (why a file was kept, which profile was used). The wizard streams the script's output as it runs and writes a log of its own, `Logs\jxl_photo\...`, for folder-list runs only: one summary across the rows. `JXLPHOTO_LOG_DIR` moves every log folder elsewhere. More: [Logs](automation.md#logs).

* * *

Part of [jxl-photo](../README.md) · [MIT License](../LICENSE)

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

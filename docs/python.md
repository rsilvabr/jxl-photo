# The scripts, from the start

jxl-photo is a set of Python scripts with a menu: batch JPEG XL conversion with **full ICC colour profile and EXIF metadata preservation**, for whole folder trees, folder lists and scheduled runs. This page is the way in. If you would rather click than type, the Windows program, JXL Photo, has a window for the same conversions: [its guide](window.md).

Tested with Capture One, Lightroom, NX Studio, Photoshop, and Fuji Hyper Utility exported 16-bit TIFFs. How large the files get: [why_jxl.md](why_jxl.md) and, camera by camera, [file_sizes.md](file_sizes.md).

**Every page about the scripts:** [the table below](#documentation).

## Is it for you?

- **Yes**, if you export 16-bit TIFFs (Capture One, Lightroom, a film scanner) or keep JPEGs, and want files a fraction of the size without losing the colour profile or the metadata.
- **Yes**, if you want phone, web or print copies made from those archives and kept in step with them, or your library is large and lives in folders: whole trees, export folders, runs from a schedule.
- **No**, if you are looking for a RAW converter or a viewer: jxl-photo starts from the files your editor exports, and the results are viewed in any program that reads JPEG XL.
- **To try it:** the menu and a dry run, which lists what a job would write and changes nothing. Everything it does, case by case: [features.md](features.md).

## Features

- **The original ICC profile comes back, lossy too.** Plain cjxl/djxl keep it only in a lossless file; a lossy one comes back with a generic profile. The encoder stores the original profile in the JXL and the decoder puts it back byte for byte, even from a lossy file ([how](guide_archive_tiffs.md#what-is-kept)).
- **TIFF → JXL masters, and back**: 16-bit, lossless or near-lossless, EXIF/XMP visible in IrfanView and XnView MP, IPTC kept; multi-page TIFFs split and rebuilt page for page; the TIFF back in its original profile, to edit again ([guide](guide_archive_tiffs.md)).
- **The right distance for each file**: in one run, 8-bit TIFFs and film scans are archived lossless while the rest gets your distance, and a scan's infrared channel comes back ([film scans](guide_archive_tiffs.md#film-scans-and-8-bit-tiffs)).
- **JPEG ↔ JXL**: lossless and 12 to 20 % smaller, with the bit-exact JPEG back on demand, a phone's HDR gain map or Motion Photo included ([guide](guide_jpeg_archive.md)).
- **Copies made from the masters**: lighter 16-bit JXLs and JPEG/PNG for sharing, with colour conversion, resize and output sharpening fitted to Capture One's presets, made again when a master or the recipe changes ([guide](guide_copies.md)).
- **Archive and replace, safely**: `--delete-source` deletes a source only after its output is written and checked, and for lossless runs proven identical; when a check cannot tell, the source stays ([what is proven](guide_delete_safely.md)).
- **Batch work**: folder modes for flat, recursive and Capture One / Lightroom export layouts ([modes](modes.md)), [manifests](README_manifest.md) and presets that run unattended ([automation](automation.md)).
- **Built for large libraries**: almost all of a run's time goes to the codec — parallel workers capped to the free memory, SSD staging, smart sync that redoes only re-exported photos, images handed between programs in memory and each output written once ([how](performance.md); [what can be turned off](speed_and_checks.md)).
- **Explorer thumbnails at once, in the right colours**, with [jxl-thumb](https://github.com/rsilvabr/jxl-thumb): the masters and copies made here carry a small preview that it shows instantly, even for a lossless 45 MP master; the menu adds one to the JXLs you already have.
- **A backup made for these files**, with [photo-backup](https://github.com/rsilvabr/photo-backup): it backs up the JXL masters, the originals and your edits, leaves out the copies jxl-photo can make again, and can keep TIFFs and JPEGs as JXL in the backup — each one checked before it counts, a JPEG back byte for byte.

Everything else it does, one line each with its link: [features.md](features.md).

| Script | What it does | Guide · Reference |
|--------|--------------|-------------------|
| `jxl_photo.py` | The interactive menu: guided jobs, Auto Mode, presets, manifests | [menu](README_jxl_tools.md) |
| `jxl_tiff_encoder.py` | TIFF → JXL masters | [guide](guide_archive_tiffs.md) · [reference](README_jxl_tiff_encoder.md) |
| `jxl_tiff_decoder.py` | JXL → TIFF, original profile restored | [guide](guide_archive_tiffs.md#get-the-tiff-back) · [reference](README_jxl_tiff_decoder.md) |
| `jxl_jpeg_transcoder.py` | JPEG ↔ JXL lossless; JXL → JPEG/PNG copies | [guide](guide_jpeg_archive.md) · [reference](README_jxl_jpeg_transcoder.md) |
| `jxl_recompressor.py` | JXL → JXL: smaller archives and 16-bit copies (sRGB, resized, sharpened) | [guide](guide_copies.md) · [reference](README_jxl_recompressor.md) |

## Install

**On Windows, without Python:** the Windows program brings the same menu, in `jxl-photo-cui.exe` ([more](related_projects.md#jxl-photo-as-a-windows-program)).

**With Python 3.9+:** download `jxl-photo-3.0.0-beta1-python.zip` from the [release page](https://github.com/rsilvabr/jxl-photo/releases/tag/v3.0.0-beta1): the scripts, the menu and the documents of that version. Then:

```powershell
pip install tifffile numpy pillow rich imagecodecs
```

plus three tools on PATH: [cjxl / djxl / jxlinfo](https://github.com/libjxl/libjxl/releases) (the `jxl-x64-windows-static` archive), [ExifTool](https://exiftool.org) and [ImageMagick](https://imagemagick.org). Then run `py jxl_photo.py`: its first line shows what it found. Step by step, with the PATH setup and troubleshooting: [install.md](install.md). `python jxl_photo.py setup` checks the tools and the Python packages, downloads what is missing, and can give jxl-photo a libjxl, ExifTool or ImageMagick of its own.

## Quick Start — the menu

Run `py jxl_photo.py`. It checks the tools, then shows the main menu. Press `1` for a new job:

![The menu in a terminal: the tools found, the main menu from 1 New job to 0 Exit, and the eight tasks of a new job, the first of them Archive TIFFs as JXL masters](images/menu.png)

A **New job** asks what to do, where, and how, then shows one review screen:

```
1  New job
   Task     1  Archive TIFFs as JXL masters
   Folder   F:\Photos\2024
   Mode     7  below _EXPORT, one subfolder     ([A] analyses the folder and suggests one)
   Quality  3  d=0.1 — near-lossless            (Enter = your default distance)
   Review   every option, its value and where it came from;
            [d] runs it dry first and comes back, [r] runs it
```

The review, before anything is written:

![The review of a job: folder, mode 6, twelve options with their values and where each came from, and the keys: r runs it, d runs it dry first, s saves it as a preset](images/review.png)

And the run, six photos into two export folders:

![A run in the terminal: six files found, and for each a metadata check with 0 differences and an OK line that names the TIFF and the new JXL](images/run.png)

Enter takes the value shown in brackets or parentheses, and `<` alone at any question of a new job goes back one step. Nothing is written before the review. The menu, screen by screen: [README_jxl_tools.md](README_jxl_tools.md). Its settings live in `.jxl_tools_config.json`, next to `jxl_photo.py` or in your user folder (Settings, menu 9, moves it).

## Auto Mode and manifests

Instead of memorizing modes 0–8, press **[A]** in the mode step of a New job: the menu reads your folder structure and *recommends* a mode — `_EXPORT` / `Export_*` folders → 6/7 (Capture One / Lightroom), deep subfolders → 3, several folders → 2, a single folder → 0 — and previews where each folder's output goes. It never runs anything you have not confirmed; **[N]** picks the mode yourself.

![Auto Mode: six TIFFs found in two export folders, mode 7 recommended with its reasons, what it would write, and four choices](images/auto_mode.png)

From there, **[P]** writes a **manifest**: a CSV with one Source → Destination row per folder, each with its own mode (and optionally its own colour space, size, sharpening, rename or export folder). Edit it in Excel, comment a row out with `#`, and run it again any time with **[M]**:

```csv
Source,Destination,Mode,Direction
F:\2025\横浜\RAW,F:\2025\横浜\JXL,0,tiff2jxl
F:\2026\京都・嵐山 [FINAL]\_EXPORT\TIFF,F:\2026\京都・嵐山 [FINAL]\_EXPORT\TIFF,6,tiff2jxl
# F:\2026\Outtakes (later)\_EXPORT\TIFF,F:\2026\Outtakes (later)\_EXPORT\TIFF,6,tiff2jxl
```

The whole manifest is checked before anything runs: two rows writing the same file, or an invalid cell, refuse it up front. Every column and the recipes, among them a whole library from masters to phone JPEGs: [README_manifest.md](README_manifest.md#7-a-whole-library-end-to-end-masters-a-16-bit-srgb-copy-phone-jpegs). Modes, one table for every script: [modes.md](modes.md).

## The scripts on their own

```
Capture One
    ↓ Export 16-bit TIFF (sRGB, AdobeRGB, ProPhoto RGB)
jxl_tiff_encoder.py      TIFF → JXL      the master: 16-bit, lossless or near-lossless
    ↓                                    (~31 MB at d=0.1, ~173 MB lossless, 45 MP)
    ├─ jxl_recompressor.py    JXL → JXL       lighter 16-bit copies: sRGB, resized, a higher distance
    ├─ jxl_jpeg_transcoder.py JXL → JPEG/PNG  for sharing or print: colour conversion, resize, sharpening
    └─ jxl_tiff_decoder.py    JXL → TIFF      the TIFF back, in its original profile, to edit again
```

```powershell
py jxl_tiff_encoder.py "F:\Photos\2024" --mode 6 --dry-run           # see first: TIFFs inside _EXPORT → JXL masters
py jxl_tiff_decoder.py "F:\Photos\2024\photo.jxl" "F:\Restored"      # JXL → TIFF, original profile restored
py jxl_jpeg_transcoder.py "F:\Photos\2024" --force-transcode         # JPEG → JXL, lossless
py jxl_jpeg_transcoder.py "F:\Photos\2024\16B_JXL" --mode 1 --force-convert --decode --to-srgb --quality 95   # JXL → sRGB JPEG
py jxl_recompressor.py "F:\Photos\Archive" --mode 1 --distance 1.0 --dry-run   # simulate a smaller archive
```

`py jxl_photo.py encode …` (or `decode`, `recompress`, `transcode`) runs the same scripts, with the names of the Windows program; flags are written in full (`--workers`, not `--work`). The encoder only writes masters, by design: colour conversion, resize and sharpening live where copies are made. Step by step: [archive TIFFs](guide_archive_tiffs.md), [JPEG archives](guide_jpeg_archive.md), [copies](guide_copies.md); every setting and flag with its default: [settings.md](settings.md).

## Good to know

- **Lossy is the default** (`--distance 0.1`, near-lossless, about a tenth of the TIFF); use `--distance 0` for a bit-exact archive. Above 0, cjxl 0.12 and newer never go below 0.05 (0.01 is encoded as 0.05). [More](behavior_and_limitations.md#lossy-is-the-default---distance-01)
- **Every page of a multi-page TIFF is converted by default**, embedded previews included, except Capture One's. [More](behavior_and_limitations.md#multi-page-tiffs-every-page-is-converted-by-default)
- **8-bit TIFFs and film scans are archived lossless** by default; SilverFast recognises the IR channel and dust removal after the round trip, other scanner programs were not tested — try one file first. [More](guide_archive_tiffs.md#film-scans-and-8-bit-tiffs)
- **The decoder never overwrites an original TIFF**, nor a decode you edited since. [More](behavior_and_limitations.md#the-decoder-never-overwrites-an-original-tiff)
- **Re-runs differ per script:** the TIFF encoder/decoder sync by date, the JPEG transcoder skips existing outputs; a changed distance redoes the copies but not the masters. [More](behavior_and_limitations.md#what-a-re-run-redoes)
- **Renaming folders:** a re-export after renaming its folder is refused by default; `--restamp-moved` (menu 5) fixes the masters' records. [More](behavior_and_limitations.md#renamed-folders-and-the-overwrite-guard)
- **Deleting the originals is never a default**, and a JXL above distance 0.1 never replaces its TIFF. [More](guide_delete_safely.md)
- **Viewers:** Windows Explorer thumbnails are slow and not colour-managed without [jxl-thumb](https://github.com/rsilvabr/jxl-thumb); IrfanView reads the EXIF only from an uncompressed box placed first, which jxl-photo writes. [More](messages.md#viewers)
- **What goes into your files:** your metadata is copied; the toolkit adds the original ICC, the encode record, a few `jxlphoto-*` markers and one `xmpMM:History` entry per write — no readable path or name — plus a 768 px thumbnail for jxl-thumb. [More](metadata_written.md)

## Why these scripts exist

I am sharing these scripts because getting all of this to work correctly was unexpectedly difficult: preserving 16-bit depth through the conversion pipeline, embedding EXIF so it is visible in IrfanView and other applications, handling the ICC profiles of Capture One exports (sRGB, AdobeRGB, ProPhoto RGB), fixing an XMP overwrite bug that destroyed original metadata and an EXIF extraction that produced corrupted data, a sync mode that reconverts only re-exported photos, and performance ([RAM usage, parallelism, staging](performance.md)). Several of those problems come from the specific combination of programs I use (Capture One, cjxl, exiftool, IrfanView); what was chosen for each, and why: [design_notes.md](design_notes.md).

## Documentation

The pages about the menu and the scripts. The pages about the window, film scans and sizes are in [the main table](../README.md#documentation); how it works inside and the whole history, in [the map of all pages](README.md).

| Page | What it is about |
|---|---|
| **Start here** | |
| [Features](features.md) | Everything it does, one or two lines each |
| [Install](install.md) | The Python version step by step |
| [The menu](README_jxl_tools.md) | Screen by screen |
| **Guides** | |
| [Archive TIFFs](guide_archive_tiffs.md) | TIFFs as JXL masters, and the TIFF back |
| [Archive JPEGs](guide_jpeg_archive.md) | JPEGs as JXL, and the same JPEG back |
| [Make copies](guide_copies.md) | Lighter JXLs, JPEGs and PNGs from the masters |
| [Delete safely](guide_delete_safely.md) | What is proven before a delete, and what is never deleted |
| [A complete folder](guide_complete_destination.md) | A photo that does not become a perfect JXL: named, its original laid beside it |
| [Folder lists](README_manifest.md) | Many folders in one run: every column, recipes |
| [Automation](automation.md) | Presets without the menu, Task Scheduler, exit codes, logs |
| **Reference** | |
| [Every setting](settings.md) · [speed and checks](speed_and_checks.md) | Each option with its default, and what can be turned off |
| The scripts: [TIFF to JXL](README_jxl_tiff_encoder.md) · [JXL to TIFF](README_jxl_tiff_decoder.md) · [JPEG and PNG](README_jxl_jpeg_transcoder.md) · [JXL to JXL](README_jxl_recompressor.md) | Every rule and option, one page for each script |
| [Modes 0 to 8](modes.md) | Where a script looks and where it writes, in one picture |
| [Limits](behavior_and_limitations.md) | Worth knowing before a large batch |
| [Messages](messages.md) | What a script said, why, and what to do: viewers, colours, refused or kept files, errors at the start |
| **History** | |
| [Upgrading](upgrading.md) | What to check when you come from an older version |
| [Known issues](known_issues.md) | Faults that changed files: which versions, how to find them, what to do |
| [Bugs mended](bug_tracking_since_v1.0.md) · [older ones](bug_tracking_archive.md) · [features since v1.0](new_features_since_v1.0.md) · [old notes](prerelease_archive.md) · [code quality](code_quality_refactoring.md) | The archive |

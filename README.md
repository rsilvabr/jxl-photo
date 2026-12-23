# jxl_photo — JXL Workflow Manager

Batch JPEG XL conversion tools with **full ICC color profile and EXIF metadata preservation**. Designed for photographers working with 16-bit TIFF files who want compact JXL archives without losing color accuracy or metadata. Tested with Capture One, Lightroom, NX Studio, Photoshop, and Fuji Hyper Utility exported 16-bit TIFFs.

**Current version: v2.31.3** (2026-12-23) · [What's new](#whats-new-in-v2313) · [Upgrading from an older version](docs/upgrading.md) · [All releases](docs/version_history.md)

**Windows program, no Python needed:** [jxl-photo-exe](https://github.com/rsilvabr/jxl-photo-exe/releases/latest) — unzip and double-click; cjxl/djxl, ExifTool, ImageMagick and jxl-thumb included.

---

## Is it for you?

- **Yes**, if you export 16-bit TIFFs (Capture One, Lightroom, a film scanner) or keep JPEGs, and want files a fraction of the size without losing the colour profile or the metadata.
- **Yes**, if you want phone, web or print copies made from those archives and kept in step with them, or your library is large and lives in folders: whole trees, export folders, runs from a schedule.
- **No**, if you are looking for a RAW converter or a viewer: jxl-photo starts from the files your editor exports, and the results are viewed in any program that reads JPEG XL.
- **To try it:** the wizard and a dry run, which lists what a job would write and changes nothing. Everything it does, case by case: [docs/features.md](docs/features.md).

---

## Why JPEG XL?

Spectacular compression with no compromise on bit depth.

- Lossless 16-bit files much smaller than TIFF and TIFF with ZIP/Deflate
- Lossy 16-bit files — small files that retain full 16-bit tonal information, something no other common format achieves (JPEG is 8-bit, TIFF lossless is large)
- This is genuinely new: small lossy files, but with 16-bit color depth

Typical sizes in MB of ProPhoto exports from Capture One (median of 10–20 photos per resolution, ISO 64–4000). ZIP is the TIFF compression tiff-workflow writes. Detail and noise move the size more than the camera does — [every distance, with the spread across the photos](docs/file_sizes.md#every-distance-from-a-16-bit-and-an-8-bit-tiff):

| Format | 45 MP (Z7, Z8) | 24 MP (Zf) | 12 MP (D700) |
|--------|:--------------:|:----------:|:------------:|
| TIFF 16-bit / with ZIP | 273 / 227 | 146 / 120 | 72 / 60 |
| TIFF 8-bit / with ZIP | 136 / 61 | 73 / 30 | 36 / 16 |
| JXL lossless, from 16-bit | 173 | 89 | 43 |
| JXL lossless, from 8-bit | 43 | 21 | 10 |
| JXL `d=0.05` (finest lossy) | 42 | 21 | 9.9 |
| JXL `d=0.1` (near-lossless) | 31 | 15 | 7.2 |
| JXL `d=0.5` (high quality) | 11 | 4.9 | 2.4 |
| JXL `d=1.0` (visually lossless) | 5.5 | 2.7 | 1.2 |
| JXL `d=3.0` (web) | 1.8 | 0.9 | 0.4 |

`d=0.1` is the default and the recommendation for masters; film scans and 8-bit TIFFs are archived lossless on their own. The grain tests behind that, the measurements and the comparison with JPEG and ZIP-compressed TIFF: [docs/why_jxl.md](docs/why_jxl.md). Per-photo numbers: [docs/file_sizes.md](docs/file_sizes.md).

---

## Features

- **The original ICC profile comes back, lossy too.** Plain cjxl/djxl keep it only in a lossless file; a lossy one comes back with a generic profile. The encoder stores the original profile in the JXL and the decoder puts it back byte for byte, even from a lossy file ([how](docs/guide_archive_tiffs.md#what-is-kept)).
- **TIFF → JXL masters, and back**: 16-bit, lossless or near-lossless, EXIF/XMP visible in IrfanView and XnView MP, IPTC kept; multi-page TIFFs split and rebuilt page for page; the TIFF back in its original profile, to edit again ([guide](docs/guide_archive_tiffs.md)).
- **The right distance for each file**: in one run, 8-bit TIFFs and film scans are archived lossless while the rest gets your distance, and a scan's infrared channel comes back ([film scans](docs/guide_archive_tiffs.md#film-scans-and-8-bit-tiffs)).
- **JPEG ↔ JXL**: lossless and about 20 % smaller, with the bit-exact JPEG back on demand, a phone's HDR gain map or Motion Photo included ([guide](docs/guide_jpeg_archive.md)).
- **Copies made from the masters**: lighter 16-bit JXLs and JPEG/PNG for sharing, with colour conversion, resize and output sharpening fitted to Capture One's presets, made again when a master or the recipe changes ([guide](docs/guide_copies.md)).
- **Archive and replace, safely**: `--delete-source` deletes a source only after its output is written and checked, and for lossless runs proven identical; when a check cannot tell, the source stays ([what is proven](docs/guide_delete_safely.md)).
- **Batch work**: folder modes for flat, recursive and Capture One / Lightroom export layouts ([modes](docs/modes.md)), [manifests](docs/README_manifest.md) and presets that run unattended ([automation](docs/automation.md)).
- **Built for large libraries**: almost all of a run's time goes to the codec — parallel workers capped to the free memory, SSD staging, smart sync that redoes only re-exported photos, images handed between programs in memory and each output written once ([how](docs/performance.md); [what can be turned off](docs/speed_and_checks.md)).
- **Explorer thumbnails at once, in the right colours**, with [jxl-thumb](https://github.com/rsilvabr/jxl-thumb): the masters and copies made here carry a small preview that it shows instantly, even for a lossless 45 MP master; the wizard adds one to the JXLs you already have.
- **A backup made for these files**, with [photo-backup](https://github.com/rsilvabr/photo-backup): it backs up the JXL masters, the originals and your edits, leaves out the copies jxl-photo can make again, and can keep TIFFs and JPEGs as JXL in the backup — each one checked before it counts, a JPEG back byte for byte.

Everything else it does, one line each with its link: [docs/features.md](docs/features.md).

| Script | What it does | Guide · Reference |
|--------|--------------|-------------------|
| `jxl_photo.py` | The interactive wizard: guided jobs, Auto Mode, presets, manifests | [wizard](docs/README_jxl_tools.md) |
| `jxl_tiff_encoder.py` | TIFF → JXL masters | [guide](docs/guide_archive_tiffs.md) · [reference](docs/README_jxl_tiff_encoder.md) |
| `jxl_tiff_decoder.py` | JXL → TIFF, original profile restored | [guide](docs/guide_archive_tiffs.md#get-the-tiff-back) · [reference](docs/README_jxl_tiff_decoder.md) |
| `jxl_jpeg_transcoder.py` | JPEG ↔ JXL lossless; JXL → JPEG/PNG copies | [guide](docs/guide_jpeg_archive.md) · [reference](docs/README_jxl_jpeg_transcoder.md) |
| `jxl_recompressor.py` | JXL → JXL: smaller archives and 16-bit copies (sRGB, resized, sharpened) | [guide](docs/guide_copies.md) · [reference](docs/README_jxl_recompressor.md) |

---

## Install

**On Windows, without Python:** [jxl-photo-exe](https://github.com/rsilvabr/jxl-photo-exe/releases/latest) — unzip and double-click.

**With Python 3.9+:**

```powershell
pip install tifffile numpy pillow rich imagecodecs
```

plus three tools on PATH: [cjxl / djxl / jxlinfo](https://github.com/libjxl/libjxl/releases) (the `jxl-x64-windows-static` archive), [ExifTool](https://exiftool.org) and [ImageMagick](https://imagemagick.org). Then run `py jxl_photo.py`: its first line shows what it found. Step by step, with the PATH setup and troubleshooting: [docs/install.md](docs/install.md). `python jxl_photo.py setup` checks the tools and the Python packages, downloads what is missing, and can give jxl-photo a libjxl, ExifTool or ImageMagick of its own.

---

## Quick Start — the wizard

Run `py jxl_photo.py`. It checks the tools, then shows the main menu:

```
┌────────────────────────────────── jxl-photo 2.31.3 — tools found ─────────────────────────────────────────┐
│ [✓] cjxl/djxl | [✓] exiftool | [✓] magick | [✓] tifffile | [✓] imagecodecs | [✓] pillow | [✓] rich        │
└───────────────────────────────────────────────────────────────────────────────────────────────────────────┘
┌──────────────────────────────────────────────── Main Menu ────────────────────────────────────────────────┐
│     CONVERT                                                                                               │
│  1  New job: archive, restore, export, recompress...                                                      │
│  2  Repeat last job: Archive TIFFs as JXL masters, mode 6, Lake trip                                      │
│  3  Presets (1 saved)                                                                                     │
│  4  Folder list (manifest): run a CSV of folders                                                          │
│     MAINTAIN                                                                                              │
│  5  Renamed or moved folders: fix the masters' path records                                               │
│  6  Explorer thumbnails for existing JXLs (jxl-thumb)                                                     │
│  7  JPEG archives (jbrd): audit, repair, EXIF for IrfanView                                               │
│  8  Reset the encoder's ICC test cache                                                                    │
│     SETTINGS                                                                                              │
│  9  Settings: wrapper defaults, script settings, reset, move                                              │
│  D  Dependencies and new releases: check again                                                            │
│  0  Exit                                                                                                  │
└───────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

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

Enter takes the value shown in brackets or parentheses, and `<` alone at any question of a new job goes back one step. Nothing is written before the review. The wizard, screen by screen: [docs/README_jxl_tools.md](docs/README_jxl_tools.md). Its settings live in `.jxl_tools_config.json`, next to `jxl_photo.py` or in your user folder (Settings, menu 9, moves it).

---

## Auto Mode and manifests

Instead of memorizing modes 0–8, press **[A]** in the mode step of a New job: the wizard reads your folder structure and *recommends* a mode — `_EXPORT` / `Export_*` folders → 6/7 (Capture One / Lightroom), deep subfolders → 3, several folders → 2, a single folder → 0 — and previews where each folder's output goes. It never runs anything you have not confirmed; **[N]** picks the mode yourself.

From there, **[P]** writes a **manifest**: a CSV with one Source → Destination row per folder, each with its own mode (and optionally its own colour space, size, sharpening, rename or export folder). Edit it in Excel, comment a row out with `#`, and run it again any time with **[M]**:

```csv
Source,Destination,Mode,Direction
F:\2025\横浜\RAW,F:\2025\横浜\JXL,0,tiff2jxl
F:\2026\京都・嵐山 [FINAL]\_EXPORT\TIFF,F:\2026\京都・嵐山 [FINAL]\_EXPORT\TIFF,6,tiff2jxl
# F:\2026\Outtakes (later)\_EXPORT\TIFF,F:\2026\Outtakes (later)\_EXPORT\TIFF,6,tiff2jxl
```

The whole manifest is checked before anything runs: two rows writing the same file, or an invalid cell, refuse it up front. Every column and the recipes, among them a whole library from masters to phone JPEGs: [docs/README_manifest.md](docs/README_manifest.md#7-a-whole-library-end-to-end-masters-a-16-bit-srgb-copy-phone-jpegs). Modes, one table for every script: [docs/modes.md](docs/modes.md).

---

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

`py jxl_photo.py encode …` (or `decode`, `recompress`, `transcode`) runs the same scripts, with the names of the Windows program; flags are written in full (`--workers`, not `--work`). The encoder only writes masters, by design: colour conversion, resize and sharpening live where copies are made. Step by step: [archive TIFFs](docs/guide_archive_tiffs.md), [JPEG archives](docs/guide_jpeg_archive.md), [copies](docs/guide_copies.md); every setting and flag with its default: [docs/settings.md](docs/settings.md).

---

## Good to know

- **Lossy is the default** (`--distance 0.1`, near-lossless, about a tenth of the TIFF); use `--distance 0` for a bit-exact archive. Above 0, cjxl 0.12 and newer never go below 0.05 (0.01 is encoded as 0.05). [More](docs/behavior_and_limitations.md#lossy-is-the-default---distance-01)
- **Every page of a multi-page TIFF is converted by default**, embedded previews included, except Capture One's. [More](docs/behavior_and_limitations.md#multi-page-tiffs-every-page-is-converted-by-default)
- **8-bit TIFFs and film scans are archived lossless** by default; SilverFast recognises the IR channel and dust removal after the round trip, other scanner programs were not tested — try one file first. [More](docs/guide_archive_tiffs.md#film-scans-and-8-bit-tiffs)
- **The decoder never overwrites an original TIFF**, nor a decode you edited since. [More](docs/behavior_and_limitations.md#the-decoder-never-overwrites-an-original-tiff)
- **Re-runs differ per script:** the TIFF encoder/decoder sync by date, the JPEG transcoder skips existing outputs; a changed distance redoes the copies but not the masters. [More](docs/behavior_and_limitations.md#what-a-re-run-redoes)
- **Renaming folders:** a re-export after renaming its folder is refused by default; `--restamp-moved` (menu 5) fixes the masters' records. [More](docs/behavior_and_limitations.md#renamed-folders-and-the-overwrite-guard)
- **Deleting the originals is never a default**, and a JXL above distance 0.1 never replaces its TIFF. [More](docs/guide_delete_safely.md)
- **Viewers:** Windows Explorer thumbnails are slow and not colour-managed without [jxl-thumb](https://github.com/rsilvabr/jxl-thumb); IrfanView reads the EXIF only from an uncompressed box placed first, which jxl-photo writes. [More](docs/troubleshooting.md#viewers)
- **What goes into your files:** your metadata is copied; the toolkit adds the original ICC, the encode record, a few `jxlphoto-*` markers and one `xmpMM:History` entry per write — no readable path or name — plus a 768 px thumbnail for jxl-thumb. [More](docs/metadata_written.md)

---

## Documentation

| Document | Contents |
|----------|----------|
| **Start here** | |
| [docs/features.md](docs/features.md) | Everything it does, case by case, one or two lines each |
| [docs/install.md](docs/install.md) | Installing the Python version step by step: downloads, PATH, the `setup` command |
| [docs/README_jxl_tools.md](docs/README_jxl_tools.md) | The wizard, screen by screen |
| **Guides** | |
| [docs/guide_archive_tiffs.md](docs/guide_archive_tiffs.md) | Archive TIFFs as JXL masters, and get them back |
| [docs/guide_jpeg_archive.md](docs/guide_jpeg_archive.md) | Keep JPEGs as JXL, and get the same JPEG back |
| [docs/guide_copies.md](docs/guide_copies.md) | Lighter JXLs, JPEGs and PNGs made from the masters |
| [docs/guide_delete_safely.md](docs/guide_delete_safely.md) | What is proven before a delete, and what is never deleted |
| [docs/guide_complete_destination.md](docs/guide_complete_destination.md) | A photo that does not become a perfect JXL: named, and its original copied (or moved) beside its JXL |
| [docs/README_manifest.md](docs/README_manifest.md) | Folder lists (manifests): every column, recipes |
| [docs/automation.md](docs/automation.md) | Presets without the menu, Task Scheduler, exit codes, logs, serve mode |
| [docs/troubleshooting.md](docs/troubleshooting.md) | Viewers, colours, refused or kept files, messages |
| **Reference** | |
| [docs/settings.md](docs/settings.md) · [speed and checks](docs/speed_and_checks.md) | Every setting and flag, with its default; what can be turned off for speed, and the risk of each |
| [docs/modes.md](docs/modes.md) | Modes 0–8: where each script looks and writes |
| [docs/README_jxl_tiff_encoder.md](docs/README_jxl_tiff_encoder.md) · [decoder](docs/README_jxl_tiff_decoder.md) · [transcoder](docs/README_jxl_jpeg_transcoder.md) · [recompressor](docs/README_jxl_recompressor.md) | Each script: its settings, options and rules |
| [docs/behavior_and_limitations.md](docs/behavior_and_limitations.md) · [metadata written](docs/metadata_written.md) | Defaults and limits worth knowing before a large batch; every field the toolkit writes into your photos, and what it reveals |
| **Background** | |
| [docs/why_jxl.md](docs/why_jxl.md) · [file sizes](docs/file_sizes.md) | Why JPEG XL: the grain tests and measurements behind the settings; sizes per camera and for film scans, and what effort 9 buys |
| [docs/performance.md](docs/performance.md) | How the toolkit stays fast, in short; the details in [performance_details.md](docs/performance_details.md) |
| [docs/design_notes.md](docs/design_notes.md) · [colour internals](docs/jxl_color_internals.md) | Why it works this way, and [how it is tested](docs/design_notes.md#how-it-is-tested); how a JXL stores colour |
| [docs/related_projects.md](docs/related_projects.md) | The Windows program, Explorer thumbnails, the TIFF-only alternative, the backup script |
| **Releases** | |
| [docs/whats_new.md](docs/whats_new.md) · [upgrading](docs/upgrading.md) | Each release in a few lines; what to check when you upgrade from an older version |
| [docs/known_issues.md](docs/known_issues.md) | The bugs that changed files an earlier version wrote: which versions, how to find those files, what to do |
| [docs/version_history.md](docs/version_history.md) · [bug tracking](docs/bug_tracking_since_v1.0.md) | Every release in detail; every bug fix since v1.0 |

---

## What's new in v2.31.3

2026-12-23. The stable release after [v2.31.2](docs/version_history.md#v2312). Your command lines, presets and manifests make the same files, except where a smaller copy or another photo would have taken a photo's place. One new choice: which programs run.

- **A smaller copy never replaces its master.** A `--depth 8` or `--none` decode, or a resized JPEG or PNG, left beside the JXL it came from is refused, not encoded over it; both files stay, exit code 1 ([what is refused, what goes through](docs/behavior_and_limitations.md#a-copy-made-from-a-jxl-never-replaces-it)). Your edits and new exports go through as before.
- **Another photo under a used name is refused too:** a roll that starts again at 0001, a second camera. The capture times are compared, then the pictures. In a run that deletes, scans without a time are compared as well; `--undated-other-scene replace` writes over instead and names each one ([the rule](docs/behavior_and_limitations.md#another-photo-of-the-same-name)).
- **Choose which libjxl, ExifTool and ImageMagick run,** for jxl-photo alone: `jxl_photo.py setup` keeps several versions and takes a link, an archive or a folder when a download fails, in the Windows program too. Nothing changes until you choose ([how](docs/install.md#which-programs-jxl-photo-runs)).
- **Closer checks and film scans:** the check of a lossy page asks for its worst part too; SilverFast scans that name a camera, and a camera's maker note beside a second page, come back as TIFFs without a flag; a photo saved again during a run is that file's error.
- **Worth a look** if you decoded or exported into the original's own place, or used a name twice in a run that deletes: [known issues](docs/known_issues.md#a-master-replaced-by-a-smaller-copy-made-from-it--before-v2313-1111-1113) shows how to find such files.

[Technical notes](docs/version_history.md#v2313) · [what to check](docs/upgrading.md) · [earlier releases, in short](docs/whats_new.md) · [every release](docs/version_history.md#release-history)

---

## About this project

I am sharing these scripts because getting all of this to work correctly was unexpectedly difficult: preserving 16-bit depth through the conversion pipeline, embedding EXIF so it is visible in IrfanView and other applications, handling the ICC profiles of Capture One exports (sRGB, AdobeRGB, ProPhoto RGB), fixing an XMP overwrite bug that destroyed original metadata and an EXIF extraction that produced corrupted data, a sync mode that reconverts only re-exported photos, and performance ([RAM usage, parallelism, staging](docs/performance.md)). Several of those problems come from the specific combination of programs I use (Capture One, cjxl, exiftool, IrfanView); what was chosen for each, and why: [docs/design_notes.md](docs/design_notes.md).

Related projects, all mine ([more on each](docs/related_projects.md)):

- [jxl-photo-exe](https://github.com/rsilvabr/jxl-photo-exe) — this toolkit as a Windows program, no Python needed. The scripts inside are byte for byte those of a release; the Python version here is the one I run every day and remains the more tested.
- [jxl-thumb](https://github.com/rsilvabr/jxl-thumb) — fast, colour-managed JXL thumbnails in Windows Explorer; it shows the preview this toolkit stores in each file.
- [tiff-workflow](https://github.com/rsilvabr/tiff-workflow) — a simpler, TIFF-only alternative: lossless ZIP recompression, no libjxl needed, much less compression.
- [photo-backup](https://github.com/rsilvabr/photo-backup) — backs up what this toolkit leaves you with: the JXL masters, the originals of the exported photos and your edits. It runs jxl-photo to keep TIFFs and JPEGs as JXL in the backup and to give them back on restore ([how much smaller](https://github.com/rsilvabr/photo-backup#smaller-with-jxl-photo)).

---

## Disclaimer

These tools were made for my personal workflow.
Use at your own risk — I am not responsible for any issues you may encounter.

However, if you find any bugs, feel free to report them to me — I will gladly try my best to improve this project.

Always test with a small batch before processing important archives.

---

## License

MIT License — feel free to use, modify, and distribute.

---

## Acknowledgments

- [libjxl](https://github.com/libjxl/libjxl) team for JPEG XL implementation  
- [ExifTool](https://exiftool.org) by Phil Harvey for metadata handling  
- [tifffile](https://github.com/cgohlke/tifffile) by Christoph Gohlke for TIFF I/O  
- [Claude](https://www.anthropic.com/claude) (Anthropic) and [DeepSeek](https://www.deepseek.com), among other AI tools, for code assistance, reviews and technical discussion

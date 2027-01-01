# Behavior, defaults and known limitations

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

*A page for looking something up, written for the menu and the scripts. Two parts serve the window too: [what a JXL cannot hold](#what-a-jxl-cannot-hold) and [whose file is that](#whose-file-is-that-before-a-photo-is-skipped). For the rest, [the guide to the window](window.md) is enough.*

[The scripts, from the start](python.md#good-to-know) keeps a one-line summary of these; the detail is here. How the tools behave by default, where other software does not follow along, and the limits worth knowing before a large batch. Every setting named here, with its default, is in [settings.md](settings.md).

**On this page:** [Defaults](#defaults-worth-knowing) · [Re-runs](#re-runs) · [Overwriting](#overwriting) · [What a JXL cannot hold](#what-a-jxl-cannot-hold) · [Deleting](#deleting) · [Windows and paths](#windows-paths-and-python) · [Scans and colour](#scans-and-colour-profiles) · [Known limits](#known-limits-by-design)

## Defaults worth knowing

### Multi-page TIFFs: every page is converted by default

`--multipage-mode` (default: `split`) writes one JXL per page (`photo.jxl`, `photo_page1.jxl`, ...) and the decoder rejoins them into a multi-page TIFF. A TIFF with a single real page produces exactly `photo.jxl`, so for ordinary photos nothing looks different.

Why every page: plenty of TIFFs are multi-page without looking like it. Capture One and many scanners append an embedded preview, and film scanners add an IR or mask page. Keeping only page 0 (`--multipage-mode ignore`) throws those pages away, and a run that deleted its sources made the loss permanent.

Embedded **thumbnail or preview** pages are kept by default (`--thumbnail-mode auto`), as `photo_page1_thumbnail.jxl`, except the tiny preview Capture One adds to every export (the programs left out are listed in `THUMBNAIL_DROP_SOFTWARE`, default: `("Capture One",)`). Scanner software can need that page: SilverFast shows "Loading..." instead of the picture for a scan without it. `--thumbnail-mode scans` keeps it only for film scans, `exclude` drops every thumbnail ([details](README_jxl_tiff_encoder.md#thumbnail-pages---thumbnail-mode)). An archive written without the thumbnails keeps that layout on a sync run; run once with `--overwrite` to add them.

A thumbnail page left out is recorded on the master (`jxlphoto-droppedpage`), and the decoder rebuilds one of the same size and role from the image, so a Capture One export comes back with its two pages (the second not identical to the original preview). Masters written by v2.31.0 or older carry no record and come back with one page less.

```powershell
py jxl_tiff_encoder.py "F:\Photos"                             # split, thumbnails kept (not Capture One's)
py jxl_tiff_encoder.py "F:\Photos" --thumbnail-mode exclude    # drop every preview page
py jxl_tiff_encoder.py "F:\Photos" --multipage-mode ignore     # page 0 only
```

In the wizard the review screen shows the multi-page policy on its own line, and `[a]` (all options) changes it. If you choose a policy that drops pages, the encoder reports the totals in the run summary, and **a run that deletes its sources refuses to delete any TIFF whose pages were dropped**. Except pages marked as previews that the run leaves out (Capture One's, or all of them with `--thumbnail-mode exclude`): they do not hold the TIFF back. Such a page is taken for a small copy of the photo by its mark; nobody compares it.

### Lossy is the default: `--distance 0.1`

The default is **near-lossless, not lossless**. At `d=0.1` a 45 MP file drops to roughly a tenth of the TIFF size, and a difference blend in Photoshop *will* show small deviations: that is the compression working as configured, not a bug. For a bit-exact archive use `--distance 0` (still about 40% smaller than an uncompressed TIFF). `--mode` (0 to 8) only decides *where* output files go; quality is `--distance` alone.

Measured ratios on real 16-bit ProPhoto photos already stored as Deflate TIFF (output divided by source):

| distance | 0 | 0.05 | 0.1 | 0.2 | 0.5 | 1.0 |
|---|---|---|---|---|---|---|
| camera files | 61–70% | 14–18% | 10–14% | 7–10% | 4–7% | 2–4% |

The spread across photos at one distance is 1.1× to 2.1×, so treat any single number as an order of magnitude, not a promise.

#### The distance floor depends on your cjxl: 0.05 from libjxl 0.12 on, 0.01 on 0.11

**cjxl 0.12 and 0.13 clamp every lossy distance at or below 0.05 to the same value.** On two real 16-bit photos, `--distance 0.005` through `0.05` produced a **byte-identical** file. The menu and the command line accept anything from 0 to 25, so `0.02` looks like it buys something, but on 0.12 it does not: stay at `0.05`, or use `--distance 0` for true lossless. The floor came with libjxl 0.12 ([PR #4238](https://github.com/libjxl/libjxl/pull/4238)): below it the DC coefficients leave the `int16` range, so the file no longer conforms to Level 5 of the JPEG XL specification. libjxl still decodes such files, but a decoder built for Level 5 may not.

**cjxl 0.11.2 has no 0.05 clamp.** Its floor is 0.01, and the steps between 0.01 and 0.05 are real. Measured on the same photos (effort 7):

| distance | cjxl 0.11.2 | cjxl 0.12.0 |
|---|---|---|
| 0.005 | same file as 0.01 | same file as 0.05 |
| 0.01 | 30.5 MB, 60.4 dB PSNR | same file as 0.05 |
| 0.02 | 24.4 MB, 56.2 dB | same file as 0.05 |
| 0.05 | 17.4 MB, 51.7 dB | 17.7 MB, 51.9 dB |
| 0.1 | 13.2 MB, 48.9 dB | 13.4 MB, 49.0 dB |

At 0.05 and above both versions write nearly the same file (0.12 is about 1–2% bigger and 0.2 dB better). The scripts read the installed cjxl version: the dead-zone warning and the recompressor's "same distance" check use 0.05 on libjxl 0.12 and later, and 0.01 before it. libjxl 0.13.0 keeps the 0.05 floor and, at the settings of the size table in [file_sizes.md](file_sizes.md), writes byte-identical files to 0.12.0 (measured 2026-11-14).

You can have both: libjxl 0.11.2 for your masters and 0.13.0 for everything else ([which programs jxl-photo runs](install.md#which-programs-jxl-photo-runs)). The wizard's list of distances then has a line for 0.01. Changing the version makes no master again: a master already there at 0.05 becomes a finer one only with `--overwrite`.

#### cjxl 0.11.2 can crash at effort 1 without loss

With `--distance 0` **and** `--effort 1`, cjxl 0.11.2 itself ends with a crash on a few pictures (1 of 136 tried here, the same one every time). Nothing is lost: the photo is an error of the run (exit code 1), no JXL is written and the source stays. The same pictures went through at effort 2 and 7, and with libjxl 0.12.0 and 0.13.0 at effort 1. If it happens, use effort 2 or higher for that run, or a newer libjxl. The Windows program brings 0.13.0.

### 8-bit sources: lossless can be *smaller* than lossy

At 8 bits, `--distance 0` produces a **smaller** file than `--distance 0.05` (43 against 47 MB, the median of 20 photos at 45 MP), and `d=0.1` is only about a quarter smaller than lossless. JXL's lossless mode is very efficient at 8 bits, while VarDCT at a very low distance carries overhead it cannot amortise. The encoder therefore archives an 8-bit TIFF lossless whenever the run's distance is 0.1 or less ([details](README_jxl_tiff_encoder.md#8-bit-tiffs-are-archived-lossless-at-low-distances-eight_bit_distance)).

### Above distance 0.1, --delete-source keeps the TIFF

Above a distance, a JXL is a smaller copy of the photo, not an archive of its TIFF. The encoder's `MASTER_MAX_DISTANCE` (default: `0.1`, a safety setting: never in the settings file) is the highest distance at which `--delete-source` deletes a TIFF. A TIFF encoded above it, by its own class (`--distance`, `--scan-distance` or `--eight-bit-distance`), is kept with a warning, and its JXL is written as usual. `--delete-skipped` judges an existing output by the distance its own record names. A lossy JXL made before v2.31.1 has no [integrity record](#a-jxl-changed-since-it-was-written-is-an-error-never-decoded-replaced-or-deleted-on-its-word), so that distance is only what the file says; one that somebody made smaller later with a plain `cjxl old.jxl new.jxl` still names the old one. If you ever did that, make those JXLs again from their TIFFs before you delete with `--delete-skipped`. See [the encoder's page](README_jxl_tiff_encoder.md#a-jxl-above-distance-01-does-not-replace-its-tiff-master_max_distance).

### A JPEG archive is rebuilt bit for bit by every libjxl

A lossless JPEG to JXL archive (`jbrd`) must give back the original JPEG with any djxl, not only the one that made it. libjxl 0.13 marks the archive of a 4:4:4 or gray JPEG for LF smoothing by default, and djxl 0.12 and 0.11 then rebuild a slightly different JPEG (or none). The transcoder turns that mark off with cjxl 0.13 and newer, so every djxl since 0.11 rebuilds its archives bit for bit, at the same size ([details](README_jxl_jpeg_transcoder.md#an-archive-every-libjxl-rebuilds-bit-for-bit)). Archives made with cjxl 0.12 or older never had the mark.

### Modes 6 and 7: which `_EXPORT` counts, and what is left out

The anchor is the first folder matching the marker at or below the input folder; only when there is none below it, the closest one above. The decoder and the recompressor leave out the other scripts' output folders below the marker, and derivatives by their `jxlphoto-derived` marker. The input may be relative, from inside the export folder too. The rules, with examples: [modes.md](modes.md#modes-6-and-7).

### The scripts' settings: in the file, or in the overlay

Each script's settings are the variables at the top of the file; `jxl_photo.py` can keep them in a JSON overlay instead, and the safety settings (deletion, confirmations, the overwrite guard, verification thresholds, `OVERWRITE`, `STRIP_METADATA`, `EMBED_ICC_IN_JXL`) are never taken from it. [Three ways to change a setting](settings.md#three-ways-to-change-a-setting).

### Which libjxl, ExifTool and ImageMagick run

The copy chosen in `jxl_photo.py setup`, when there is one; else the PATH's, or the Windows program's own. A chosen copy runs even when another lies in the current folder or beside `python.exe`, where Windows looks first. When it is gone or is another version than the one chosen, no run starts; when it goes away during a run, that is each file's error. It is decided once per process: a run already going keeps its copy. [How to choose](install.md#which-programs-jxl-photo-runs).

## Re-runs

### Default re-run behavior differs per script

The TIFF encoder and decoder default to **smart sync**: they reconvert when the source is newer than the existing output (there is no plain "skip existing" mode on their command lines). The JPEG transcoder **skips existing outputs** by default. `--overwrite` redoes everything, `--sync` redoes what is newer. See each script's page.

### What a re-run redoes

This is with sync, the wizard's and the presets' default (`--sync`, also the encoder's and the decoder's own default).

| You change | Master (encoder) | JXL copy (recompressor) | JPEG / PNG copy (transcoder) |
|---|---|---|---|
| The TIFF (re-exported) | redone | redone (its master is newer) | redone (its master is newer) |
| The distance, up or down | **kept**: run once with `--overwrite` | redone | n/a |
| The effort | **kept** | redone if higher, kept if lower | n/a |
| Colour, resize, sharpening (`none`/`screen`/`print`) | n/a | redone | redone |
| Sharpening sigma / gain / threshold | n/a | kept | kept |
| JPEG quality | n/a | n/a | redone for a copy that was colour-converted, resized or sharpened |
| PNG bit depth | n/a | n/a | redone for such a copy |
| Any of these on a plain export (no colour conversion, resize or sharpening) | n/a | n/a | **kept**: run once with `--overwrite` |

Why each column behaves as it does:

- **A master follows its TIFF, not the settings.** The encoder's sync compares dates only: a master is encoded again when its TIFF is newer. A new distance or effort applies to new TIFFs, and to existing ones only with `--overwrite` (a rebuild). That is deliberate: the master is the archive, a rebuild of a large library takes hours, and a wrong value saved in a preset must not quietly re-encode every master once the TIFFs are gone. Reading every master's record on each sync would also slow every run down.
- **A JPEG that is there already is not written again.** Getting JPEGs back from their archives into the folder of the originals leaves each JPEG that is the very same, byte for byte, as it is, with its date, also with `--overwrite` (`SKIP (up to date: the same JPEG is there, byte for byte)`).
- **A TIFF you decoded back beside its JXL is not a new version.** It is newer than the JXL, but while it is exactly what the decoder wrote from it, the encoder's sync keeps the JXL (`SKIP (sync: decoded from this JXL and not changed, JXL kept)`): encoding it again could only make the master smaller or worse. That holds when the JXL was mended or got a small picture since (menu 6): the pictures of the two are compared then. Change a pixel or a tag in it, add a caption or a page, and it is encoded at the distance you ask for; so it is when the JXL is not what its integrity record names, so damaged. A JXL that you rated or captioned later, in another program, keeps that: what only the JXL has does not count as a change of the TIFF. When the comparison itself fails (the JXL cannot be decoded, ExifTool gives no answer, a file is locked for a moment), the JXL stays as it is, with a warning: run it again. If the warning comes at every run, `--overwrite` makes the JXL again from the TIFF. The small preview page that the decoder adds is never taken for a photo. This holds for masters and TIFFs of v2.8.1 and newer; a TIFF from which an older decoder left a tag out (some did, up to v2.31.0) counts as changed. `--overwrite` encodes it in any case.
- **A copy follows its master and its recipe.** Each copy records the recipe it was made with, for example `jxlphoto-derived:sRGB@long2048+screen/d0.7e7`. A newer master, or a recipe that differs from the one asked for, makes it again. In a JXL copy the recipe includes the distance and the effort (`REDERIVE_ON_ENCODE_CHANGE`, default: `True`); at the same distance only a higher effort counts (`REDERIVE_ON_LOWER_EFFORT`, default: `False`, changes that), because a lower one would spend a run on a larger file. Copies written by v2.6.2 or older carry no distance in their recipe and are kept.
- **A JPEG or PNG copy has a recipe when it was colour-converted, resized or sharpened** (`jxlphoto-derived:sRGB@long2048+screen/q70`): a JPEG records its quality, a PNG its depth (`/b16`). A change of colour profile, size, sharpening, quality or depth makes it again. A plain export has no recipe, so for it only a newer master counts. Copies written by v2.31.0 or older may lack the quality or the depth, and a part a file does not carry is never compared.
- **What the recipe does not record is not compared:** the sharpening's sigma, gain and threshold (only `screen` or `print` is). After changing one of those, run once with `--overwrite`.
- After a rebuild of the masters, every master is newer than its copies, so the next sync of the copies redoes them all.

## Overwriting

### The decoder never overwrites an original TIFF

The encoder's default mode 0 leaves `photo.tif` and `photo.jxl` side by side, and the JXL is newer. The decoder only overwrites TIFFs it wrote itself (they carry its `jxlphoto-src` marker); any other TIFF is **refused**: not decoded over, its JXL never deleted, and listed at the end of the run. Decode into another folder (`--mode 1` or `3`), or pass `--overwrite` if replacing it is really intended. Details: [original TIFF masters are never overwritten](README_jxl_tiff_decoder.md#original-tiff-masters-are-never-overwritten).

The same goes for a decode you **edited** after decoding it (Photoshop keeps the marker): each decode records its pixels, and one whose pixels changed is refused like a master ([a decode you edited](README_jxl_tiff_decoder.md#a-decode-you-edited-afterwards-is-not-decoded-over)). The JPEG and PNG files the transcoder exports from a JXL follow the same rule: an export edited afterwards is refused by `--sync` and by a changed recipe, and `--overwrite` replaces it with a warning ([an export you edited](README_jxl_jpeg_transcoder.md#an-export-you-edited-is-not-written-over)).

### A copy made from a JXL never replaces it

A TIFF, JPEG or PNG made from a JXL often holds less than it: 8 bits, another profile or none, a smaller size, a maker note that did not fit. When such a copy sits where the original was, the next TIFF → JXL or JPEG/PNG → JXL run would encode it over that JXL, and the smaller copy would be the only one left. That is refused: the JXL stays, the copy stays, the other files are converted, and the run ends with exit code 1. `--overwrite`, `--sync`, `--no-overwrite-guard`, `--provenance` and a delete do not change it, and a dry run says it too.

- **TIFFs (encoder):** a decode with `--depth 8`, `--none`, `--matrix` or `--basic` with another profile than the master's, one whose colours are an approximation, one that lost a maker note, also after you edited it or saved a `--depth 8` decode again at 16 bits (it still holds 256 levels); a decode another program turned into 8 bits; the decode of a float or deeper-than-16-bit JXL of another program, also over a JXL that does not say what it was made from, for it can be the very one; and a TIFF with no profile and no XMP whose picture is the JXL's, or nearly, while the JXL holds more: a `--none` decode of v2.31.2 or older, a TIFF that never got the title or the profile the JXL has, or a copy saved at 8 bits without either after a small retouch. The message says what the JXL holds.
- **JPEGs and PNGs (transcoder):** a plain export never replaces the JXL it names, nor a JXL that names no source (another program's: it can be the very one, its folder renamed or its bytes changed since), and a resized, sharpened or colour-converted one never replaces a master.
- **JXLs (recompressor):** a JXL made from such a decode or export, recompressed over the master in the output folder: fewer bits than the master, or no colour profile where it has one. Your own new 8-bit export, and a full decode you retouched, go through.

**What to do with a refused file:**

- You only needed the copy for another program: delete it, or keep it in another folder.
- You edited it and want the edit archived: rename it, and it gets a JXL of its own that follows its later edits; or decode again at full quality and edit that one.
- You really want it in the master's place: move that JXL to another folder first.

**What goes through as before:** a full decode you retouched, resized or cropped; a new export, at any depth; an original put back from a backup; a scan without a profile whose EXIF you corrected; a reduced copy worked on in a folder of its own, with its own JXL.

A program that saves the copy without its XMP removes the marks. It is then recognised only when it has no profile either and its picture is unchanged or nearly.

### Another photo of the same name

A name and a date say nothing about the photo: scanner rolls that start again at 0001, a second camera body, a counter past 9999. For every source whose output is there already, every script looks at the capture time (`DateTimeOriginal`, with the fraction of a second where both have it) of both files, in every mode, with every flag and in a dry run too:

- **Two different times, and the run would skip the file as up to date:** refused. It is another photo, or the time of one of the two was changed since.
- **Two different times, and the run would write over the output:** when a camera wrote both times, the two pictures are compared, whatever their tones, colours and size, the whole picture and its middle (without the outer 15 % of each side, where a white or black border makes any two photos alike). The same scene goes through (you corrected the clock and exported again); another scene is refused. So is the same photo when its clock was corrected and its picture no longer lies in the same place: **cropped, straightened, turned, mirrored, corrected for the lens, or scanned again** with the film a little elsewhere (about 1 % of the picture is enough). An inverted negative counts as another scene. (A TIFF that came back from that very JXL goes through all the same.) When a camera wrote only one of them, or neither (a roll's date), likeness is not enough: the two must be [proven to be one photo](#what-proves-that-an-output-is-this-photos). A roll whose date you corrected goes through; a scan whose date you corrected **and** whose picture you edited before the next run is refused: run Sync between the two steps, or move the old JXL to another folder. A copy (an export, a derivative) follows its master and is not asked, except where the run deletes the master: a 16-bit PNG made with `--delete-source` is then asked like any other output. (A JPEG or an 8-bit PNG never lets its JXL go, so it is not asked, with that option either.)
- **A JXL that is certainly made from another file:** its record names `foto.jpg` beside your `foto.tif`, or it is a lossless JPEG archive. Refused. `.tif` for `.tiff` or `.jpg` for `.jpeg` is a renamed file, not another one, and a JPEG, PNG or TIFF this toolkit made from a JXL (its mark says so) lies beside its master as before.
- **A run that deletes its sources**, where no camera wrote the time of both files (scans: no time, or one given to the roll, the same or not in both): the output is written over only by a file that is [proven to be its photo](#what-proves-that-an-output-is-this-photos), because it can be the only copy of an older one. So the same scan goes through when it came back from a backup, got tags or a date, or came back from its JXL and was then worked on or cropped. **A scan that was worked on elsewhere and saved under its old name is refused**, and so is what cannot be told (an empty frame, an output nobody can decode): give it another name, or move the old output to another folder. `--undated-other-scene replace` (`UNDATED_OTHER_SCENE`, or "Undated photos" in the wizard's review) writes over it instead, and the log names each one, every page of a TIFF that is not proven (`written over: ...`). A program that keeps the file's date (film-metadata-injector, `exiftool -P`) changes nothing for `--sync`: the scans are "up to date" and their JXLs stay without the time until that folder runs once with `--overwrite` ([the commands](upgrading.md#v2313-from-v2312-a-copy-made-from-a-jxl-is-refused-in-its-place-and-so-is-another-photo-of-the-same-name), JPEG scans included). Without a delete the newer file replaces the older one's output.
- **Any run, where an original left** for [`jxl-photo set aside`](guide_delete_safely.md#the-folder-jxl-photo-set-aside) and did not come back: its name is free, a scanner that starts again at 0001 takes it, and the output there can be the only copy of the older photo, also when the originals were deleted for good since. So a file there goes on only with [the same proof](#what-proves-that-an-output-is-this-photos), whatever the dates say, unless a camera wrote the same capture time in both: a new scan with an older date is refused too, where it would be called up to date, and so is the same photo edited since. The journals in that folder tell which places those are; one that is there and cannot be read, or not whole, means that every file without a camera's capture time is asked so, in every run whose photos or outputs lie on that drive (the log names the journal; for a copy of a journal, below, in every run that has it). A dated folder that was deleted by hand, or moved to another disk, has no journal there any more: the window of jxl-photo keeps a copy, and every run of the same Windows user reads it, also one at the prompt or by a `.bat`. The same copy tells it where the photos themselves went to another disk, with their JXLs. A run on another computer or under another Windows user cannot know, nor can any run where the originals were set aside without the window: there, give new scans names of their own.
- **Any run that would write over a JXL that is marked as its photo's only copy.** Since v3.0.0-beta2 a JXL made by a run that deletes its originals remembers that (`jxlphoto-only:1`, [what it is](metadata_written.md#markers-in-xmp-dcrelation)). A plain `--sync` or `--overwrite`, days later or on another computer, then asks for [the same proof](#what-proves-that-an-output-is-this-photos) before it writes over it: what a run that deletes asks, a plain one asks there too. (Where a camera wrote the time of both files, nothing changes: the same time goes through, two different ones by the comparison above.) So does a run with `--no-overwrite-guard`. What is only skipped is not asked. The new JXL of a photo that is proven, from a file that stays, has no mark: its original is there again, and the next edit is everyday.
  - **A copy made by the recompressor** of such a JXL is marked too: after you edit the photo and archive it again, that copy is asked once (its picture is another one now). Move the old copy, or let it be made anew.
  - **It can ask too often:** a gate that kept the original after its JXL was finished (a failed check, a Ctrl+C) leaves the mark in it, and an edit of that original is then refused. Where it is known before that the original stays (a distance above `MASTER_MAX_DISTANCE`, content the JXL leaves out), there is no mark. Move the JXL away, or use `--undated-other-scene replace`.
  - **Not marked:** JXLs made before v3.0.0-beta2; those whose originals you deleted by hand; originals deleted by a later run than the one that made the JXL (`--delete-skipped`); originals moved, not deleted (`--move-originals`, set aside: those have their journal); a JXL the recompressor copied byte for byte. A **lossless JPEG archive** is never written into, and needs no mark: no script writes over one with a file that does not have the bytes of its JPEG.

When a run wrote over JXLs with files that name no camera's time and nobody asked for a proof, it says at its end how many: `Made again from files without a camera's time: 12 JXL(s)`. If you edited those scans, or their tags, that is what you wanted. If other photos had taken over the names of older ones, look for the older photos in your backup.

- **Any run that would skip a file whose output does not say that it is this file's.** Since v3.0.0-beta2. The output's record names another folder, or it is a lossless JPEG archive (which has no record) and one of the two names no capture time. That is a renamed folder, or another photo of the same name that has no JXL at all: a second roll 0001, 0002... into the folder of the first one, or two recipes of one shot. Until then both were "up to date", exit 0. Now [one file of each folder is compared](#whose-file-is-that-before-a-photo-is-skipped).

A refused file and the output both stay, whatever `--overwrite` or `--no-overwrite-guard` say (nor does `--undated-other-scene replace` let two different capture times through); the others go on, and the run ends with exit code 1, so at every run until one of the two files is moved or renamed ([what to do](messages.md#a-file-was-refused)).

**What cannot be told** stays as it was: a photo saved under the very **path** of an older one, with the same capture time or without one, is "up to date" when its file is older than the JXL (a TIFF or PNG, or a JPEG converted from its pixels: the record names that path). Its original is still there, but it has no JXL: give each roll its own folder and each recipe its own name. **Newer, it is written over the older one:** two cameras with the same second under one name, in every run, because the same time written by a camera is the best sign of the same photo and a new crop of it is an everyday thing; two scans without a time, or with one time given to both rolls, in a run that deletes nothing, where the JXL has no mark. Then the run cannot know that the first original is gone (an **earlier** run of v3.0.0-beta1 or older deleted it, or you did): it only counts them at its end. Keep each roll in its own folder. The comparison of two camera photos does not tell two pages of text or two test charts apart.

### Whose file is that, before a photo is skipped

A file whose output is up to date is skipped by its name and the dates. Every script looks whether the output says that it is this file's, in a dry run too:

| The output | What happens |
|---|---|
| names this path, on any drive letter | skipped, nothing said, nothing more read |
| names another folder | **one file of each folder is compared**, the smallest one. The same: the folder was renamed, all of it stays skipped, one line in the log, exit code 0. Not the same: every file of that folder is compared, each one that is not the photo of its output is [refused](#another-photo-of-the-same-name) and named, exit code 1; the others stay skipped |
| is a lossless JPEG archive, and one of the two names no capture time | the same, against the JPEG that was packed. Without its line in `checksums.md5`: the next row |
| says nothing (an older version, another program, `--strip`) | skipped, and counted: `Up to date by name only`. A warning where the folder has new photos too. Not counted where a camera wrote the same capture time in both |
| cannot be read (damaged, or compressed by an older version) | skipped, and counted apart |

**The same** means [proven](#what-proves-that-an-output-is-this-photos): the same bytes, else the same picture, else decoded from that very JXL. So a renamed folder whose TIFFs got a title or another compression with their old dates stays quiet. What cannot be decoded or read is no verdict, and refuses nothing.

**What it costs.** A folder without a doubt: nothing. Else one file of a folder, 12 folders in a run at most (first those that also have photos without an output, then those whose outputs name another folder, then the largest), and all files of a folder that has three or fewer. That is some seconds for TIFFs on an SSD and about half a minute on a hard disk, at **every** run: nothing is remembered. `--restamp-moved` (encoder) compares every file once, mends the records, and ends it. The log says how many folders were not compared. Where the compared file is **not** the same, all files of that folder are read and decoded, at every run until you rename or move the ones it names.

**What it does not see:** a single other photo in a renamed folder of more than three files whose compared file is the right one. **And it can name the right photo:** a dark scan in a renamed folder, its JXL lossy, its tags rewritten under the file's old date, in a run at another distance or effort than that of the JXL. Then neither way of [the proof](#what-proves-that-an-output-is-this-photos) can tell. `--restamp-moved` right after renaming a folder, before anything else, avoids it. It never lets a source be deleted: a run that deletes asks its own proof, as before (in the modes that drop the folder structure it asks that of every output that is there, so nothing is compared here; the same where *Free up space* takes originals out).

Small differences between the scripts: the **decoder** names every TIFF that was decoded from another JXL in any case, and ends with 0; it only adds whether the folder was renamed (`--provenance content` then takes those TIFFs for what they are). A **copy** that is resized, sharpened or in other colours (JXL, JPEG or PNG) names no master, so it is not compared; it can be made again. Any other JPEG or PNG made from a JXL is refused only where it shows another scene.

`Up to date, the output records another folder`, `Up to date, another folder, and compared: the same photo`, `Up to date by name only` and `Up to date, the output's record could not be read` are the counts in `--summary-json` (`extras`), at the end of a manifest, and in the window.

### What proves that an output is this photo's

Scans that show the same film edge, holder or white border are alike whatever they show, so where an output can be the only copy of its photo, being alike proves nothing. One of these does:

- **the same bytes:** the output's record names them (`jxlphoto-srcsum`; for a packed JPEG its line in `checksums.md5`);
- **the same picture**, only its metadata changed: equal pixel by pixel against a JXL without loss, else proven [part by part](#when-a-lossy-jxl-is-proven-to-hold-a-picture). Or, where that cannot be told, **the run would write the very picture data that is there already** (one encode more, for such a file only): so a scan that only got a date goes through at any distance. After a change of distance, effort or libjxl a scan of little contrast can miss both although nobody touched its picture (without the second way, 5 of 36 real scans at 0.1): move the old JXL to another folder;
- **a TIFF that came back from that very JXL**, whatever was done to it since: our decoder writes into it which bytes and which pixels it was made of, and that holds when the JXL was rated or tagged later. A program that saves the TIFF without its XMP takes this away. (Do not copy all tags of such a TIFF into another scan of the same name. When the two have one shape and show two scenes, that is noticed; otherwise the other scan passes too.)

The other scripts ask the same of their own files: the decoder of the TIFF it would replace, the recompressor of two JXLs made from the same file, the transcoder of a JPEG or PNG. **A camera wrote the time** when the file names an exposure time or an aperture, and the time is not one of the first ten minutes of the day without a fraction of a second: film-metadata-injector gives a roll that has only a date midnight plus one second a frame, also film that was copied with a camera. So a photo taken in those ten minutes with a camera that writes no fraction, and an export that lost its exposure (some stitched pictures), are asked like scans. A roll's date **with** a time in film copied with a camera gives every frame that one time, and it reads like a camera's: keep such rolls in folders of their own.

### A JPEG exported again

A JPEG packed without loss has a JXL that gives back that very file, byte for byte. After you export the photo again, the JXL still holds the **older** JPEG, and it may be the only file that does. So a run does not replace it: the new JPEG is refused as "the lossless archive of a DIFFERENT JPEG", exit code 1, at every run until the old JXL is moved.

`--new-export replace` (`NEW_EXPORT` in the transcoder, "JPEG exported again" in the wizard's options, kept in a preset) does that move for you, **only when time, size and scene are the same**:

- both JPEGs name a capture time (`DateTimeOriginal`), and the times are equal, the fraction of a second included. Without a fraction in both it is the same second: two frames of a burst can then pass for one photo, and the older one is in the folder below, whole;
- the two have the same size in pixels, or one is the other turned by 90 degrees. The web and the print JPEG of one photo are two files to keep: under one name in one JXL folder, the second is refused;
- the two pictures show the same scene, whatever their tones. A clearly cropped or straightened photo counts as another picture; one that lost 1 % or was straightened by 1 degree, at the same size, is still taken as the same;
- the old JXL still gives its JPEG back, and it can be renamed on its own drive: not in a cloud folder, no link, no path longer than 259 characters in the new place.

Anything else is refused as before, with the reason. Then the new JXL is made and proven first, the old one is renamed whole into a folder of its own in [`jxl-photo set aside`](guide_delete_safely.md#the-folder-jxl-photo-set-aside), `<date and time> older JXLs, keep`, with its line of `checksums.md5`, and the new one takes its place. Each JXL in that folder is the only file that still gives the older JPEG back. When `checksums.md5` cannot be changed at that moment (read-only, or open in another program for longer than a few seconds), nothing is replaced: the old JXL stays, the photo is named, exit code 1. A run that is stopped between the two steps leaves the name empty and the old JXL whole in that folder; the next run, with the option or without it, makes the new one and says where the old one is. Is the JPEG gone by then, the next run of the transcoder that reads the folder of the JXLs or of the JPEGs puts the old JXL back and says so (`PUT BACK`). Where that cannot be told or done (the journal of that folder cannot be read, a drive is away, the folder of the JXLs is gone, the file is open, the run was stopped in the very moment the new JXL took its place), it stays, is named with the reason, and the run ends with 1. Is the JPEG in a folder with another name by now, it gets its JXL there, and the older one stays set aside; where nothing tells that it is the same photo, the older one is named with exit code 1 once, and with one line in later runs. A JXL that you deleted after the new one was in place does not come back. Not covered: a part of the library on another disk that is mounted as a folder below the one you name; name that folder itself. A dry run counts these files as replaced and says `the old one is set aside`. Copies made from that JXL follow at their next `--sync`, as after any newer master.

**Ten or more at once, and over half of the JXLs there are**, are not replaced: a program that writes into every JPEG would otherwise renew the whole archive each night. JPEG and JXL stay as they are, each is named, exit code 1; the rest of the run is done. What counts is one run of the script, or the whole folder list of a preset, and in it the JXLs of the JPEGs that are there. Did you export them again, run it once by hand with the number it named: `--new-export-yes 40`, or `jxl_photo.py --run-preset NAME --new-export-yes 40`. It says yes to as many as that and is never kept in a preset. Nothing remembers that they were stopped: once more photos are in that step and they are no longer over half, or fewer than ten, a later run replaces them, and sets the older ones aside whole.

Where only the photo's data changed (a rating, keywords) and the picture is the same bit for bit, the log and the summary say so.

Never together with `--delete-source` (exit 2). TIFFs need no such option: a TIFF exported again replaces its JXL at the next sync.

### Renamed folders and the overwrite guard

Every output records the full path of the file that made it (`jxlphoto-src`) and a hash of its bytes (`jxlphoto-srcsum`). Before overwriting an existing output, every run checks that record: one made from another path is refused. That protects the only copy of a photo when an earlier run deleted its source and a different photo with the same name now lands on the same output.

A renamed or moved folder changes the path. Renaming alone breaks nothing: the next sync sees nothing newer and skips (it [compares one file of each such folder](#whose-file-is-that-before-a-photo-is-skipped) and says in one line how many outputs record another folder). But re-exporting a photo after renaming its folder (or a full `--overwrite` rebuild) is refused, with a message that points here. Renaming inside Lightroom's Folders panel, in Capture One or in Explorer is the same thing on disk.

**Which setting to use:**

- **You sync, and you rename or move folders anywhere on the path to the photo** (an event folder, a year folder, a drive letter), and you never delete sources with the toolkit: turn the guard off. Command line `--no-overwrite-guard`, `OVERWRITE_GUARD = False` at the top of the script (default: `True`), or "Overwrite guard: off" in the wizard (saved in the preset). Each overwrite it would have refused is logged.
- **You keep your folder names stable** (typical with Lightroom, whose catalog tracks folders by path): keep the default.
- **You keep the guard on but renamed a folder:** before re-editing any photo in it, run the encoder once with `--restamp-moved` on that folder (menu 5 of `jxl_photo.py`: dry run first). It rewrites the path record of every master whose TIFF is unchanged, in seconds, without re-encoding (file dates kept, so derivative runs do not redo them). Masters whose TIFF was already edited are listed: move those old JXLs to another folder and sync again, and delete them only once the new ones are made. **Another photo of the same name** is listed there too: give that TIFF another name, and keep the JXL, which can be the only copy of its photo. A JXL whose TIFF was decoded from a JXL is listed apart: that JXL is the master, keep it.
- **A scheduled sync can do this on every run:** `--restamp-then-sync` restamps the unchanged masters first and then syncs in the same pass (opt-in; it reads the record of every existing master, and it is refused with any deletion).

**Never with deletion:** `--no-overwrite-guard` together with `--delete-source` is refused (exit 2).

**When the record cannot be read** (ExifTool's planning read failed or stalled, a very busy disk or a file locked by another program; or the file's XMP packet is damaged and ExifTool cannot parse it): the existing output is refused too, with "its provenance markers could not be read", in every script. Re-run once the disk is quiet. With the guard off it is overwritten with a warning, like a record naming another path. "Cannot tell" is never taken for "no record".

**Still protected with the guard off:** a lossless JPEG archive (`jbrd`) of a different JPEG, an original TIFF master or an edited decode, a file a derivative run did not write, and a JXL that [a copy made from it](#a-copy-made-from-a-jxl-never-replaces-it) would replace.

**A lossy JXL to JPEG/PNG run with `--sync`** refuses to replace a JPEG or PNG that carries no `jxlphoto-src` marker: every JPEG or PNG this decode writes carries one, so a marker-less file is not a file the tool converted (typically the camera's own JPEG beside the master). `--overwrite` replaces it; `--no-overwrite-guard` does not lift the refusal.

**Two runs writing one folder at once:** each output is replaced only if it is still what the run found when it planned; a file another run wrote there meanwhile is left alone, this run's source is kept and the run ends with exit code 1 (encoder, JPEG transcoder, recompressor).

**Before deleting a source, every script flushes the output to the disk.** An output it cannot flush keeps its source with a `KEEP` line, a read-only file included (an archive you protected, under `--delete-skipped`). A file rewritten in place (the recompressor, the thumbnail refresh, the restamp, `--repair-jbrd`) is flushed before it replaces the original; on a volume that cannot flush, nothing is replaced in place.

## What a JXL cannot hold

**In short:** almost everything in a photo comes along. These are the things you might miss. The run names every such photo and never deletes its original.

| In the photo | What happens |
|---|---|
| **Layers** (Photoshop, Affinity) | The JXL holds the finished picture. The layers stay in the TIFF only |
| **Photoshop's own data above 64 MB, or a DNG's private data** | Left out |
| **A TIFF with 10 or 12 bits, or with 1, 2 or 4** | Not converted. The TIFF stays as it is |
| **The HDR part of a phone's JPEG** (gain map) | Kept when the JPEG is packed whole, as is usual. Left out of a lossy copy |
| **A phone photo with a long video in it** | Not packed. The JPEG stays as it is |

You can stop here. The rest of this part is for those who need the details: [layers, bit depths and IPTC](#layers-odd-bit-depths-iptc) · [EXIF and maker notes](#the-masters-exif-is-the-tiffs-as-stored) · [turned JPEGs](#a-jxl-made-from-a-rotated-jpeg) · [JPEGs with a damaged EXIF](#a-jpeg-with-a-malformed-exif-converted-lossy-to-jxl) · [HDR photos](#a-jpeg-with-an-hdr-gain-map-converted-lossy-to-jxl) · [lossy copies](#what-a-lossy-jpeg-or-png--jxl-leaves-out)

### Layers, odd bit depths, IPTC

- **Layered TIFFs.** A TIFF with Photoshop layers (tag 37724), with a private tag too large to carry (Affinity Photo's document), with Photoshop image resources (tag 34377) larger than 64 MB or stored in a type other than bytes or with DNG private data (tag 50740) is archived without them. The run says so for each such file, with or without a delete (`Not carried | <file> | this TIFF holds ...`), and `--delete-source` and `--delete-skipped` **keep** such a TIFF (`KEEP source`); there is no flag to release it. A TIFF whose content could not be checked is kept the same way. A Photoshop block (with its preview, print settings, saved paths) and a private tag up to 64 MB are carried (in the tag box above 4 KB) and come back in the decoded TIFF byte for byte.
- **10/12-bit (and 1/2/4-bit) TIFFs are refused.** The values would be archived unscaled, 16 times darker than the original. The file gets an ERROR and stays. A master an old version wrote from such a TIFF holds those unscaled values: `--delete-skipped` never takes it as the TIFF's archive (`KEEP source`). 8- and 16-bit TIFFs are unaffected.
- **IPTC (IIM), the older keyword and caption block, has no box in a JXL, but a TIFF's is carried.** The encoder copies the IPTC fields the XMP lacks into the XMP, and keeps the whole block, whatever its size, in a `jxlphoto-tifftag:33723` marker that the decoder writes back ([which fields](metadata_written.md#iptc-copied-into-the-xmp)). A JPEG converted lossy to JXL gets the same copy of those fields into its XMP; the fields outside that list (urgency, the IIM's own record versions) are not carried. The lossless JPEG archive (`jbrd`) keeps everything.
- **Empty XMP elements of a TIFF do not reach the master.** ExifTool, which rewrites the XMP block when the encoder adds its fields, drops elements with an empty value (an empty `dc:Creator`, for one). Nothing with a value is lost.
- **XMP lists over 1000 items are cut in a JPEG or PNG export.** ExifTool copies at most 1000 items of one list field (Photoshop's `DocumentAncestors` is the usual one) when the transcoder copies the XMP into a JPEG or PNG, and says so as a warning. The master keeps the whole list.
- **A `dc:Relation` value keeps its text:** "1.50", "1e3", "007", "true", "True", "null" come back as written, in the master and in the TIFF decoded from it. With an ExifTool that does not know the `StructFormat=JSONQ` option the toolkit asks for, only "True" loses its capital ("true"); the other values are unaffected.

### The master's EXIF is the TIFF's, as stored

The encoder writes each page's EXIF (IFD0, ExifIFD, InteropIFD, GPS) into the JXL as one block built from the TIFF page's own directories: every tag keeps its type, count and bytes, the tags ExifTool does not know included, and nothing is added. A maker note whose format holds no offset, SilverFast's (`LSI1`) or one that is plain text, is part of the block from the start, byte for byte, whatever camera the TIFF names and wherever the note sat. Any other maker note is copied by ExifTool, which moves it inside the file and corrects its offsets, so other programs can still read it. One ExifTool cannot copy cleanly (it warns, or reads another thing back) goes in as the TIFF stores it, at the same place in the EXIF as in the TIFF, so the offsets inside it still point inside it, with a WARNING (`Maker note as stored`). One that cannot sit there (the EXIF would grow past 60 KB) goes anywhere only when it holds no such offset; otherwise it is left out, said per file (`Not carried`) and marked in the JXL (`jxlphoto-leftout`), and `--delete-source` keeps the TIFF. A TIFF in a folder whose path has a `%` gives the same master as anywhere else. A tag the block cannot hold (a value over 1 MiB, a 64-bit or IFD type, which only a BigTIFF has) is not carried: the run says it per file (`Not carried`) and `--delete-source` keeps the TIFF. A later page of a multi-page TIFF with no EXIF of its own gets page 0's and the mark `jxlphoto-exif:inherited`, which the decoder takes out again. The decoder gives each page of the TIFF it writes its JXL's EXIF block the same way, as stored ([what comes back](README_jxl_tiff_decoder.md#metadata-what-comes-back)); only a block that cannot be read as stored is copied tag by tag (`EXIF copied tag by tag`).

### A JXL made from a rotated JPEG

The JXL's codestream carries the JPEG's orientation, so `djxl` already turns the pixels. A decode to PNG or TIFF, and a recompression, therefore set the copied EXIF Orientation to 1 (and remove XMP `tiff:Orientation`); the picture is shown once, the right way up. Such an upright output also drops the EXIF thumbnail (it shows the stored, lying order) and, for a quarter turn, swaps ExifImageWidth and ExifImageHeight (a TIFF has no EXIF thumbnail: only the sizes). **A decode to JPEG gives the original back**: the pixels in the order the camera stored them and the original EXIF Orientation, an exact reordering before the one JPEG encode, so nothing is lost by it. `--jpeg-orientation upright` (setting `JPEG_ORIENTATION`, default: `"original"`) keeps the turned pixels with Orientation 1, which is also what a PC without ImageMagick writes. A recompressed copy records the JPEG's orientation as `jxlphoto-orientation:<n>`, since its own codestream no longer has it. The orientation is read with `jxlinfo` (it ships with libjxl, next to `djxl`) or, without it, from the JXL's header directly. The bit-exact JPEG recovery returns the original JPEG, Orientation included, and a TIFF to JXL to TIFF chain keeps the TIFF's own Orientation.

### A JPEG with a malformed EXIF, converted lossy to JXL

`--force-convert --from-jpeg` (distance above 0) writes the JPEG's EXIF block into the JXL **as stored**: the APP1 payload, byte for byte, written with the file's other metadata in ExifTool's last command, so ExifTool never has to read or rebuild it. A JPEG whose EXIF ExifTool calls malformed (a broken thumbnail IFD, maker notes it cannot parse: a Nokia N73's `[minor] Maker notes could not be parsed`, an HTC Desire 626's `[minor] Bad MakerNotes offset`) converts like any other, with its EXIF and maker notes as the camera wrote them, in one encode; a rotated one keeps its orientation in the codestream. The output is read back: an EXIF that did not land as written is an error (`METADATA PARTIAL`) and the JXL is removed.

Only when ExifTool refuses that last command does the file go the old way once: the EXIF copied tag by tag (log line `EXIF copied tag by tag`), which may rewrite a few values. A copy that still fails is the file's error, and its message names the way out: the lossless transcode (`--force-transcode`, no `--distance`) writes no metadata and keeps the JPEG's EXIF as it is, bit-exact. The toolkit never tells ExifTool to ignore minor errors on its own. Nothing is deleted after an error.

### A JPEG with an HDR gain map, converted lossy to JXL

Phones write HDR photos as a standard JPEG followed by a second, smaller image, the gain map, which an HDR screen uses to show the highlights brighter (Android's Ultra HDR, ISO 21496-1, Apple's HDR gain map). `cjxl` encodes the first image of the file, so a pixel re-encode (`--force-convert --from-jpeg` at a distance above 0) gives a JXL with the standard picture only. The run says so per file (`HDR gain map not carried`), and **`--delete-source` and `--delete-skipped` keep such a JPEG** (`KEEP (the JPEG carries an HDR gain map ...)`): it is the only copy of the gain map. There is no flag to release it. The file's content decides, not its name: a JPEG named `.png` is judged as a JPEG, and a source that cannot be read is kept. The XMP that announces a gain map (`hdrgm:Version`, the container directory) is removed from the lossy JXL and from every JPEG or PNG decoded from one, since the file does not hold it.

The lossless transcode (the default for JPEGs, `--force-transcode`) keeps the whole file, so the JPEG comes back bit for bit, gain map included, and deletes as usual; a JPEG with more than 4,260,096 bytes (about 4.26 MB) after its picture (a Motion Photo with a long video) is more than the JXL format can hold and stays a JPEG, with an error ([phone photos](guide_jpeg_archive.md#phone-photos)). A camera's MPO (Nikon, Panasonic, Sony: preview images after the picture) has no gain map and is not held back, when its MPF index calls every image after the first a preview ("Large Thumbnail"), each of them is a complete JPEG inside the file and smaller than the picture, and nothing but padding lies around them (a camera's fill of up to 512 bytes before a preview is allowed). Any other image an MPF index lists (a stereo pair, a disparity or depth image, an undefined type), an index that cannot be read, images appended without an index that are not smaller than the picture or that the XMP announces (a depth map, a portrait's second image) keep the JPEG the same way.

### What a lossy JPEG or PNG → JXL leaves out

A pixel re-encode (`--force-convert`, a distance above 0, or any PNG) carries the picture, the colour profile, the EXIF, the XMP and the IPTC of a JPEG; of a PNG, the picture, the colour chunks (`iCCP`, `cICP`, `sRGB`, `gAMA`, `cHRM`), `eXIf` and the XMP, and -- as markers in the XMP, up to 4 KB of chunk data in all -- its `pHYs`, `tIME`, `sBIT`, `bKGD` and text chunks other than EXIF and XMP, which a PNG exported from that JXL gets back as chunks (with the PNG's own colour chunks and not the ones djxl writes for the same colour; [the markers](metadata_written.md#markers-in-xmp-dcrelation)). Everything else among the segments of the picture (in its header, or between the scans of a progressive JPEG) is **left out**: a JPEG's comment (`COM`), a phone's or camera's own APP segment (JUMBF/C2PA, FLIR thermal data, GoPro, FlashPix, a vendor's APP3 to APP15, even one the toolkit has never seen) and the Photoshop resources other than IPTC (saved paths, print settings); a PNG's chunks past those 4 KB, any private or unknown chunk, and data after its end (`IEND`; NUL padding does not count). The colour chunks reach the JXL as its colour encoding (measured with libjxl 0.13: `sRGB`, `gAMA`, `cHRM` and `cICP` read back with `jxlinfo`). The run names them per file, with or without a delete (`Not carried | <file> | ...`; `orNT`, the one byte in which ImageMagick notes the turn of a photo, is only a line in the log when the JXL says the same turn, and is named as a loss when it does not), and **`--delete-source` and `--delete-skipped` keep such a source** (`KEEP (the JPEG holds ...` / `KEEP (the PNG holds ...`). The JPEG's own structure (JFIF, Adobe APP14, an EXIF or Photoshop thumbnail) is not content and does not hold it back. A Photoshop resolution resource (0x03ED, ResolutionInfo) that is the only resource left out, exactly 16 bytes and unnamed, and gives the same horizontal and vertical resolution as the EXIF (XResolution, YResolution) with all four of its units the EXIF's ResolutionUnit is carried by that EXIF; one that differs in anything or cannot be read is left out. A comment (`COM`) or `APP11` segment with nothing in it (no byte after its length, or at most 4 NUL bytes) is not content; any other byte, a space included, is. Photoshop's Save for Web block (an `APP12` segment starting with `Ducky`) is ignored when it holds its quality setting and nothing else; one with a comment, a copyright or any other record, and any other `APP12`, is left out. The lossless JPEG archive keeps every byte and deletes as usual. A JPEG or PNG decoded from such an archive is the standard picture. The JXL format has a place for a gain map (the `jhgm` box), but `cjxl` and `djxl` have no option to write or apply one, so the toolkit does not carry it into a lossy JXL.

## Deleting

What is proven before each delete, and the full list of what is never deleted: [guide_delete_safely.md](guide_delete_safely.md#what-is-never-deleted). The cases below are the ones that surprise people.

### When a lossy JXL is proven to hold a picture

A lossless JXL gives the same pixels back, or it holds another picture. A lossy one is always a little off, and one number for the whole picture proves nothing: two very dark scans (linear negatives) are near each other whatever they show, and a bright holder around them makes any difference look small. So where nothing but the picture can tell (`--provenance adopt`, and a file under a name whose original [left](#another-photo-of-the-same-name)), the two are compared in 8 x 8 parts: every part must have the same brightness and forms, and the grain the JXL still shows must be the file's own. The grain is what tells two frames of one roll, or two shots from a tripod, apart. One part that fails is enough for a no, and what cannot be told is a no too. A no never costs a file: both stay, named.

The same photo is not proven, and both files stay, when its JXL keeps too little of the grain: very dark scans above distance 0.1 (a few already below it), some scans with a wide border at distance 1 and some photos at 2, blank frames, a picture that is even black or white over a good part of its middle, 8-bit negatives, pictures under 64 pixels on a side. Where an original left, the whole picture must also be no further off than a thousandth of its own contrast, as before: a film scan in a JXL above distance 0.05 is then often asked about, though it is the same. A small retouch is not seen.

**Two digital photos from a tripod, of a scene that did not move, can pass for one picture** when it is sharp everywhere and their noise is low; `--provenance adopt` therefore compares their capture times first, and two that differ are refused whatever the pictures say.

### A mark that was put on a JXL later deletes nothing

An encode writes into the JXL which TIFF it was made from, together with the picture. A later `--delete-skipped` (also `--move-originals`, *Free up space* and the delete for good) goes by that record and by the bytes of the TIFF. `--provenance adopt` writes the same record into a JXL that is there already, and that says only which TIFF claimed it. So for such a JXL the picture itself is asked again before its TIFF goes: equal for a lossless one, [part by part](#when-a-lossy-jxl-is-proven-to-hold-a-picture) for a lossy one, also with `VERIFY_ROUNDTRIP = False`. What is not proven stays, named, with the reason.

A JXL counts as one of these unless it shows that an encode wrote the record: its history says "from image/tiff to image/jxl" by jxl-photo, and its marks stand in the order in which an encode writes them. That holds for every master since v2.13.0, also after `--restamp-moved` or a recompression. **Masters of v2.0.0 to v2.12.0 have no history and are asked too** (the check of the metadata often keeps their TIFFs already), and so is one whose history another program dropped. An ordinary photo passes; a very dark scan may not, and its TIFF then stays until it is archived again under another name. So does a TIFF in which something was retouched since, and, in a run without loss (film scans by default), one whose JXL is lossy. Not told apart: a master of v2.13.0 to v2.31.0 from which somebody took exactly the two marks out, adopted by a version before v3.0.0-beta2.

### A JPEG or 8-bit PNG made from a JXL never deletes it

A JXL decoded to a JPEG, or to an 8-bit PNG, is not a copy of the master: it has fewer bits and, for a JPEG, a lossy encode. `--force-convert --decode` to JPEG or 8-bit PNG with `--delete-source` is refused (exit 2), auto mode keeps each such JXL with a `KEEP` line, and the wizard refuses the combination before it asks for the HHMM time. The bit-exact recovery of a lossless JPEG archive and a 16-bit PNG still delete, behind their checks ([the transcoder's page](README_jxl_jpeg_transcoder.md#a-jxl--jpeg-or-8-bit-png-conversion-never-deletes-the-jxl)).

### A float, deeper-than-16-bit or animated JXL is not deleted by a decode

A decode to TIFF (16-bit integers, first frame) or to a 16-bit PNG is not a full copy of a JXL that holds floating-point or deeper-than-16-bit samples, and the TIFF decode is not one of an animation either (the PNG keeps the frames). `--delete-source` keeps such a JXL (`KEPT`). The toolkit's own masters are never any of these; this concerns JXLs from other programs. The run asks `jxlinfo` and also reads the JXL's header in Python: without `jxlinfo` the header decides, and when neither can tell, the JXL is kept.

### A reduced decode never deletes its master, in a later run either

A TIFF decoded at `--depth 8` from a 16-bit master, through `--matrix` (with or without `--target-icc`), with `--basic` attaching another profile than the master's, converted from a lossy ICC blob of a scanner profile (an approximation), or with a later page's maker note left out (`Not carried into the TIFF`), is not a copy of the master. The run that writes it keeps the JXL, and the TIFF says so (`jxlphoto-reduced:<what>` in its XMP), so a later `--delete-source --delete-skipped` keeps the JXL too (`KEPT ... is a reduced decode`). TIFFs written by v2.31.0 or older are recognised by their content: a page shallower than the JXL's recorded depth, a scanner profile over a lossy ICC blob, an embedded profile other than the one the JXL carries (or none). Decode again without the option, with `--overwrite`, to delete the JXL. Nor does the encoder ever write such a TIFF over its master: [a copy made from a JXL never replaces it](#a-copy-made-from-a-jxl-never-replaces-it).

### A JXL → 16-bit PNG keeps a page of a multi-page TIFF and a scan with infrared

A 16-bit PNG holds one page and calls a fourth channel alpha. `--force-convert --decode --format png --bit-depth 16 --delete-source` therefore keeps a master that is one page of a split multi-page TIFF (`jxlphoto-mpg`, or `jxlphoto-pages` above 1) and a master whose extra channel is a scanner's infrared (`jxlphoto-extrasamples:0`): only the decoder puts those back as they were.

### A source whose output leaves metadata out is kept

Every output is read back and compared with its source, tag by tag. What the conversion changes on purpose passes in silence; what the output has no place for (a JPEG's comment or a phone's own APP segment, an XMP copied field by field, a private TIFF tag over the tag box's 64 MB, a later page's own XMP in a decoded TIFF, which holds one packet, page 0's; the EXIF tags an ExifTool older than 12.71 adds; an EXIF that had to be copied tag by tag; a camera maker note ExifTool cannot read, rewritten by its copy; what the encoder already said it does not carry; the pages `--multipage-mode ignore` leaves out or a split whose page JXL is gone) keeps the source: one warning per file, `Metadata left out`, and no delete or in-place replacement for it. Any other difference is the file's error (exit 1). An output with something left out is written and usable; one with an unexpected difference takes no final name. An output a run finds already there (`--delete-skipped`) is judged on what it holds of its source's metadata, not on the toolkit's own marks an older version did not write yet: an archive without its source's tags (a bare `cjxl` file adopted with `--provenance adopt`) keeps its TIFF. An output an older version wrote, before that route wrote the EXIF as stored, is not held back for what that version's ExifTool copy changed without changing a value (the tags ExifTool calls mandatory, a fraction written with other numbers for the same value, a SHORT for a LONG, a GPS position written in seconds, a text without its trailing spaces); anything else, a tag lost included, keeps its source. A maker note of the source's size must hold the same bytes, apart from the offsets that moved with it; a note ExifTool rebuilt (another size) is judged by ExifTool's reading of both, which does not see every byte of it. [The messages](messages.md#metadata-check-n-differences-in-the-log)

### A moved original lives in the JXL's folder only

`--move-originals` (the wizard's `[m]` on *Imperfect photos*) leaves the original of an imperfect TIFF beside its JXL and deletes it where it was. Back up the JXL folder: its backup is the original's backup (a backup of that folder made before the move does not hold it; photo-backup sees the file as moved). The move takes the TIFF only: its sidecars (`.xmp`, `.pp3`, a `.dop`) stay where the photo was, and a catalogue (Lightroom, Capture One, NX Studio) that knew the photo there now misses it until you point it to the new place. A moved original edited where it is does not get its JXL made again, and a re-export of the same photo is not sent while the older original is there. [Copied or moved](guide_complete_destination.md#copied-or-moved).

### A move out of staging that fails is an error

If the finished output cannot be moved from the staging folder to its destination (the old file is open in a viewer, say), the file counts as an error: the summary says so and the exit code is 1. A staged file that is gone when its folder leaves staging is the same error (`STAGING FILE MISSING`); it used to count as written. The source is kept, and the next `--sync` run does the file again. A move to another drive is a copy, read back and compared with the staged file before it takes the output's name (`VERIFY_STAGING_COPY`, default: `True`; a run that deletes always compares). A file that appears at the output's name during the copy is never replaced: either case is an error of that file, with the output kept in staging (`MOVE FAILED, kept in staging`).

### A file changed during a run is never deleted or written over on an older judgement

A delete gate judges a source and its output, and acts later: after the whole run, on a big batch. Right before it deletes, every gate asks again whether the file it judged is still that file. A source re-exported or saved over meanwhile, or an output saved over (a TIFF cropped in an editor), keeps the source (`KEEP` / `KEPT`). The transcoder refuses to replace a JPEG's archive when that JPEG changed after the run planned it (the next run judges the new version), a photo saved again while it is being encoded is an error of that file, with no JXL, and the next run archives the new version, and `--provenance adopt` does not stamp a TIFF that changed after it was compared.

### Originals set aside, then deleted for good

What lies in a dated folder of [`jxl-photo set aside`](guide_delete_safely.md#deleting-for-good-what-was-set-aside) can be deleted for good in a second step, each photo proven again against its JXL right before. What to know:

- **It takes about as long as the first step:** every TIFF's JXL is decoded and compared again, every JPEG is rebuilt again.
- **The JXL has to be where it was** when the original was set aside. After you renamed or moved the library, the originals stay ("its JXL is not where it was"): put the folder's name back, or delete by hand.
- **A photo written over in the folder with its old size and date** is still on the list you are shown; it is found out when it is read, and stays.
- **One star is enough to keep a TIFF.** The data in the JXL has to equal the original's. A JXL that was given a rating, a title, keywords or the like after it was made no longer does, so its TIFF stays, today and at every later try; the same happens when the JXL lost something, or could not be read just then. The answer names what was found, and does not judge whether it matters. If you want such TIFFs to go, rate after this step. JPEGs packed without loss are not concerned.
- **An original with a second name** (a hard link) and a write-protected one stay.
- **Nothing can bring them back:** no Recycle Bin, no way back. The JXL is then the only file of that photo.

## Windows, paths and Python

### No `%` in the temp folder

ExifTool reads a `%` in the name of a file it writes, or reads a tag from, as a format code, and the scripts keep such files in their temp folder. So every script stops before its first file (exit code 2, the folder named) when that folder has a `%` in its path: `TEMP_DIR` at the top of the script or in the overlay, else Windows' TEMP and TMP. Photos and folders with `%` in their names are fine; only the temp folder is concerned.

### No TMP of 261 characters or more

On Windows, a process whose TMP (its TEMP when TMP is not set) is 261 characters or longer hangs when it starts another program, with nothing on the screen; Python starting `cmd` hangs the same way. The scripts start cjxl, djxl and ExifTool for every photo, so every script, a serve process and the wizard stop at their start (exit code 2, the variable named) when TMP is that long. Windows' own TMP is far shorter: only a program that points TMP at a very deep folder meets it. `TEMP_DIR` is not concerned.

A temp folder of **233 to 260 characters** is not refused, but when ImageMagick is on the PATH the run logs one WARNING: the scripts give ImageMagick no long-path prefix, so a file that needs it (an Explorer thumbnail, a colour conversion) may fail on its own while the rest goes on. Nothing is lost; point `TEMP_DIR` (or TEMP and TMP) to a shorter folder.

### Before Python 3.12.7: the output folder before the options

Python's command-line parser before 3.12.7 does not take the output folder after an option: `script INPUT --mode 2 OUTPUT` stops with a usage error (exit code 2, nothing written), while `script INPUT OUTPUT --mode 2` works on every Python. Python 3.12.7 and 3.13.1 fixed it (3.13.0 still has it). The wizard, its presets and its manifests always write the second form. [Which Python](install.md#which-python)

### A folder whose name ends in a space or a dot

Windows cannot open a name that ends in a space or a dot (it drops them), so the files in such a folder, made on a Mac, through a network share or by another program, are not seen. Every script names such folders (or files) in one WARNING per run; the exit code does not change. Rename the folder to include its files.

## Scans and colour profiles

### Film scanners: IR channel / Digital ICE

A **SilverFast** scan (image, thumbnail, IR page) archived with the defaults and decoded back opens in SilverFast with its IR channel and dust removal (iSRD) recognised and its browser icon: checked on a slide and a negative, also after recompressing the master. It takes the IR page's role (`SubfileType` 4), the thumbnail page (`--thumbnail-mode auto`), SilverFast's own XMP settings (copied as one block) and its private TIFF tags. Masters archived by v2.16.x or older do not carry them: re-archive those scans from their TIFFs with `--overwrite`. Other scanner programs (VueScan, Epson Scan, ...) were not tested; **test one file before converting a whole archive.** [Details](README_jxl_tiff_encoder.md#film-scans-and-their-scanner-software)

Film scans are archived **lossless** by default, whatever `--distance` the rest of the run uses (`SCAN_DISTANCE`, default: `0.0`; `--scan-distance`), and the recompressor never re-encodes them lossy unless asked (`--on-scan`). A raw negative's later processing magnifies even a small loss, and a scan can only be redone by scanning again. `--scan-distance same` treats them like any TIFF; `--scan-scope raw` keeps only raw scans lossless. [Details](README_jxl_tiff_encoder.md#film-scans-are-archived-lossless-scan_distance)

8-bit TIFFs that are not scans are archived **lossless** when the run's distance is 0.1 or less (`EIGHT_BIT_DISTANCE`, default: `"auto"`, with `EIGHT_BIT_LOSSLESS_UP_TO` at `0.1`): lossless is small for them, and `d=0.05` would come out larger. `--eight-bit-distance same` treats them like any TIFF, a number gives them their own distance. [Details](README_jxl_tiff_encoder.md#8-bit-tiffs-are-archived-lossless-at-low-distances-eight_bit_distance)

### Scanner ICC profiles and lossy encoding

Scanner ICC profiles (SilverFast `SFprofT`, for one) can cause `cjxl` to produce very dark images in lossy mode. The encoder works around this by not embedding the ICC in the intermediate PNG and restoring it into the reconstructed TIFF (`--icc-png-strategy`, default: `cautious`). The JXL file may therefore display with shifted colours in some viewers, but the TIFF round trip is accurate. For scanner workflows, treat **JXL as the backup container and the reconstructed TIFF as the final image**.

### Matrix decode mode is 8-bit internally

The decoder's Matrix mode (`--matrix`, for colour-space conversion via LittleCMS) quantizes pixels to 8 bits for the transform and scales the result back to 16 bits. Effective precision is 8 bits in that mode only; use **Roundtrip mode** (the default) for full 16-bit fidelity. Matrix mode refuses a lossless master (djxl does not name the space of its output rightly there: an error for the file, no TIFF), and `--target-icc` without `--matrix` stops the run with exit 2.

### eciRGB v2, scanner profiles and other table-curve ICC profiles

Most profiles have a native JPEG XL form (a pure gamma, sRGB, Rec.2020, DCI-P3...), and those round-trip correctly: ProPhoto, Elle's LargeRGB g2.2, Adobe RGB and Wide Gamut, wide gamut intact. Profiles whose tone curve is a **table** (eciRGB v2's L* curve, scanner LUT profiles, ROMM RGB with its linear toe) have none: in lossy mode cjxl then stores the whole ICC, and djxl decodes such a file to **linear sRGB**, not to the original space.

The encoder's default `cautious` ICC strategy detects most of these and encodes them "skip" (verified correct round trips for eciRGB v2 and Epson scanner profiles; the JXL itself then shows wrong colours in viewers, because it is tagged sRGB). A table-curve profile that passes the cautious check is embedded as an ICC blob, and then the decoder detects it from djxl's own `--icc_out`/`--orig_icc_out` output and decodes to float, CONVERTING to the original profile (51.9 dB measured, against 15.4 dB for pasting the ICC over the pixels); the derivative paths of the recompressor and the transcoder do the same. Decoding such a file needs ImageMagick on PATH; without it the decode fails closed instead of writing a wrong-colour TIFF. Measurements and the mechanism: [Lossy JXL with an ICC blob](jxl_color_internals.md#lossy-jxl-with-an-icc-blob-what-djxl-returns-measured-2026-09-25).

### A damaged TIFF is an error, never converted or deleted

tifffile reads a TIFF whose strip is cut short, empty or past the end of the file without an error: it fills what is missing with zeros. A chain of pages cut in the middle gives fewer pages, also without an error. Before the encoder reads a TIFF, the toolkit checks it with a reader of its own: the chain of pages to its end, every strip or tile inside the file and as long as its rows need, every Deflate strip inflated whole (its checksum checked), every JPEG strip with its start and end markers. A TIFF that fails is an `ERROR` ("the TIFF is damaged or cut short", with the reason): nothing is written for it, it is never deleted, and the run ends with exit 1. The decoder checks the TIFFs it writes the same way, and reads them back to compare their pixels with the decode before it deletes a JXL. What no reader can find: a changed byte inside an uncompressed, LZW, PackBits or JPEG strip, which has no checksum (a changed bit in an LZW strip reads without an error, with other pixels). Such a TIFF is archived as it is, with the wrong pixels it holds. A text tag in another encoding than UTF-8 or Windows-1252 (a description in Shift-JIS) is not damage.

### A damaged JPEG or PNG is an error, never converted or deleted

cjxl encodes a cut JPEG or a PNG with a changed byte without an error: the JPEG decoder fills the missing part with grey, and libpng only warns about a failed checksum. Before a pixel encode (`--force-convert`; a JPEG at `--distance 0` is its own bytes and is proven by its reconstruction), the transcoder checks the source: every PNG chunk's CRC and its image data inflated to exactly the size its header asks for; a JPEG's end marker, cjxl's strict JPEG parser and, with ImageMagick on the PATH, libjpeg's own read (its line "Invalid SOS parameters for sequential JPEG", which many phones' JPEGs give, is not damage); a 4:1:1 JPEG, like a CMYK, 12-bit or arithmetic-coded one, by ImageMagick alone (a weaker check than cjxl's parser and libjpeg together: of 300 damaged copies of a 4:1:1 JPEG it refused 129, 43 %, against 188 of 300, 63 %, for a comparable 4:2:2 JPEG checked by both). Data after the picture (a Motion Photo's video) is not read. A file that fails is an `ERROR` ("the image is damaged or cut short", with the reason): nothing is written for it, it is never deleted, and the run ends with exit 1. Then the JXL is decoded and compared with the source before the source is deleted: every frame of an animated PNG; at the precision its `sBIT` gives for a PNG that holds fewer bits than it stores (one step of that precision allowed, from 3 significant bits: cjxl keeps those bits only). With a different `sBIT` per channel, the smallest decides the step for every channel: at worst a sound source is kept (`KEEP`), never a wrong one deleted. Measured on the 70 sound JPEGs and 10 PNGs of the test set: no false alarm.

Sound files that are still refused (an `ERROR`, the source kept, nothing deleted): a JPEG with zeros as padding before its end marker (libjpeg says "Corrupt JPEG data: N extraneous bytes", the words of zeros inside its image data); a progressive JPEG with a restart marker every row (cjxl's strict reader refuses it with the words of real damage, so the error says "the image cannot be proven whole"); a PNG whose image data inflates to more bytes than its header asks for (libpng only warns "Too much image data"). Convert such a file once with another program, or keep it as it is.

What cannot be found: a JPEG has no checksum, so a bit changed, or a few bytes removed, inside its image data that every decoder accepts converts as it is (the JXL holds the same changed picture, and the comparison agrees with it). Without ImageMagick, 8 KB of zeros in the middle of a JPEG's image data are not seen either: cjxl reads them without a word, only libjpeg says "Corrupt JPEG data". A JPEG whose profile cjxl keeps as a lossy ICC blob (a camera or display profile with a table curve) converts, but cannot be compared, since djxl returns it in linear sRGB: its source is kept (`KEEP (the picture could not be compared with its JXL: ...)`); measured on the test set, 3 files of 80 (2 JPEGs, 1 PNG).

### A JXL changed since it was written is an error, never decoded, replaced or deleted on its word

A lossless JXL has no checksum of its own, and djxl decodes most changed bits with exit 0 and other pixels: of 80 single bits flipped across a lossless master's codestream (effort 1), djxl accepted 77. Every JXL the toolkit encodes from pixels carries an integrity record, a hash of its codestream (`jxlphoto-codesum`, [details](metadata_written.md#markers-in-xmp-dcrelation)); metadata edits and the order of the boxes do not change it. A JXL whose record names other picture data is an `ERROR` ("its picture data does not match its integrity record (changed or damaged since, or the record is)") in the decoder, the transcoder and the recompressor (its Explorer thumbnail refresh included): nothing is decoded from it, it is never replaced in place, and it never proves a source archived; the encoder's `--restamp-moved` does not rewrite it either. A file another program re-encoded but whose XMP it kept gives the same error, and so does a bit changed in the record itself: the error says that the two do not match, not which one changed. A record that cannot be checked (the file locked by another program, cut short) is treated the same way.

A sound JXL can be refused too. A version of the toolkit before v2.31.1, or an editor that keeps the XMP, copies a master's dc:Relation, its record included, into the file it writes from that master: a recompression in place or into another folder, a decode and then an encode, a re-save. The new file is whole, but its record names the master's picture data, not its own, so this version refuses it like a damaged one. So do not run a version before 2.31.1 over masters this version wrote. The way out, for a file you know was written that way (a bit changed on the disk needs the file from a backup instead): look at its picture, then remove the record with `exiftool -overwrite_original "-XMP-dc:Relation-=jxlphoto-codesum:<hex>" file.jxl`, where `<hex>` is the value `exiftool -XMP-dc:Relation file.jxl` lists. Copy the file first, and do this on a local disk: in a JXL made from a JPEG any edit with ExifTool rebuilds the maker note, and a preview in it can be lost. The file then has no record: the next run uses it as before and counts it in the "carry no integrity record" line instead of the error (if the error stays, the value removed was not the one the file carries). A recompression of it writes a new record of its own.

What cannot be checked: a JXL written before v2.31.1, by another program, or with `--strip` has no record. It is used as before, and a line at the end of the run counts such files ("N file(s) carry no integrity record ... their picture data could not be checked"); [known issues](known_issues.md) says how to list them. A JPEG archive (jbrd) never carries one: the JPEG it rebuilds, compared with `checksums.md5`, is its proof.

## Known limits, by design

- **The recompressor does not prove the origin of an output made from a JXL without a marker** (a third party's, or one older than the markers). With `--delete-source` and then `--sync` or `--overwrite` into the same destination, in a folder that gathers several origins (modes 2, 0 with a destination, 4 to 7), a file of the same name can replace the only copy. Masters of the encoder (with `jxlphoto-src`/`srcsum`) are refused. Workaround: do not combine `--delete-source` with `--on-unknown copy|convert` into a shared destination, and check with `--dry-run` first.
- **The decoder's `--overwrite` replaces any TIFF in the destination**, an original master included; with `--sync` both are refused. With `OVERWRITE_GUARD` off, the master of a deleted photo can be replaced by another photo with the same name.
- **After a kill, `<uuid>_*.jxl` leftovers stay in the staging folder**; only `--clean-staging` removes them.
- **The Explorer thumbnail box is a 768 px copy of the image as it was encoded.** A program that edits only the metadata (ExifTool, a caption, tags) keeps the box, and the thumbnail still shows the photo. A program that changes the pixels writes a new file and drops the box (measured: ImageMagick's crop, cjxl reading the JXL, GIMP 3.2 and darktable 5.4, those two even on a plain re-save). jxl-thumb never shows a thumbnail whose image data changed, so this matters only for privacy. A program could replace the image and copy the other boxes as they were; none is known to. That file would still hold a small copy of the old version. If you crop or retouch a photo to hide something, export a new file before you share it.

### Viewer quirks (not data loss)

Explorer, IrfanView and XnView MP each show a JXL differently from its real content in some cases. The table, with the cause and what to do: [messages.md](messages.md#viewers).

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

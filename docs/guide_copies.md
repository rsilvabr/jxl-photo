# Copies from your masters: lighter JXLs, JPEGs and PNGs

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

*This page is about the menu and the scripts. Using the window? [Find by task](README.md#i-want-to) leads to its pages.*

How to make the files you share, send to a lab or keep on a phone, from the JXL masters. The masters stay as they are; the copies are made again on their own when a master changes.

**On this page:** [In short](#in-short) · [A lighter JXL](#a-lighter-16-bit-jxl-copy) · [JPEG or PNG](#jpeg-or-png-for-sharing) · [Colour](#colour-conversion) · [Resize and sharpen](#resize-and-sharpening) · [Names and folders](#names-and-folders) · [Masters are safe](#a-copy-never-replaces-a-master) · [Re-runs](#what-a-re-run-redoes) · [A smaller archive](#recompress-an-archive-smaller) · [Recipes](#recipes) · [Every option](#every-option)

## In short

- **What it does.** From each master JXL it makes a copy: a lighter 16-bit JXL, a JPEG or a PNG, with or without a colour conversion (sRGB, Adobe RGB, a lab's profile), a resize and output sharpening.
- **What you get.** One copy per master, in a folder of its own, with the recipe it was made with written into the file. A later run with the same recipe skips it; a newer master or another recipe makes it again.
- **What stays protected.** A copy never replaces a master, never deletes one and can never be taken for one ([below](#a-copy-never-replaces-a-master)).
- **What it needs.** Masters made by this toolkit (from TIFFs, see [archiving TIFFs](guide_archive_tiffs.md)), plus djxl, ImageMagick and Pillow for any colour conversion, resize or sharpening ([install.md](install.md)).

| What you want | In the wizard (menu 1, New job) | On the command line |
|---|---|---|
| A lighter or resized JXL | task 3, *Make smaller or resized JXL copies* | `jxl_recompressor.py` |
| JPEGs | task 4, *Export JPEGs for sharing (lossy)* | `jxl_jpeg_transcoder.py --force-convert --decode` |
| PNGs | task 5, *Export PNGs* | `jxl_jpeg_transcoder.py --force-convert --decode --format png` |

In the wizard the review screen has rows for the distance or quality, the colour, the size and the sharpening; the `[a]` screen has every other option of the script ([the review screen](README_jxl_tools.md#the-review-screen)). The command lines below are what the review's `[c]` prints for the same jobs.

### Is it for you?

- **Yes**, when you keep JXL masters and want delivery files that stay in step with them: change a master, run the same command again, and only its copies are made again.
- **Yes**, for several kinds of copy from one master (a light JXL, phone JPEGs, lab PNGs), each in its own folder and with its own recipe ([recipes](#recipes)).
- **JXLs from other programs** work too. They have no encode record, so the recompressor cannot tell whether a re-encode gains anything and converts them (`--on-unknown`, default: `convert`).
- **Not from a TIFF directly**: the encoder only writes masters, so archive the TIFF first ([archiving TIFFs](guide_archive_tiffs.md)). Copies are 8-bit JPEGs, 8- or 16-bit PNGs and 16-bit JXLs, in RGB or grey: no CMYK and no HDR output.

## A lighter 16-bit JXL copy

A master at distance 0.1 (the encoder's default) is about 31 MB for a 45 MP photo. At distance 1.0 (the recompressor's default, "visually lossless" in JPEG XL's own terms) the same photo is about 6 MB ([measured](file_sizes.md)), still 16 bits, still in the master's colour space unless you ask for another. It is the copy to put on a laptop, in a cloud folder or anywhere a JPEG would lose too much.

```powershell
# Every master under each _EXPORT\16B_JXL folder, into _EXPORT\16B_JXL_small, at distance 1.0
py jxl_recompressor.py "D:\Photos\2025" --mode 7 --export-subfolder 16B_JXL --distance 1.0 --sync

# The same, for one folder of masters, into a recompressed_jxl folder inside it
py jxl_recompressor.py "D:\Photos\2025\Trip [final]\16B_JXL" --mode 1 --distance 1.0
```

- Only a copy that gains something is encoded. A master already at the distance you ask for, or a coarser one, is not encoded again: the command line asks (`--on-downgrade`, default: `ask`, which an unattended run reads as *skip*), the wizard copies it as it is (its "Already good enough" row, default: `copy`).
- A film scan is copied as it is, not re-encoded lossy (`--on-scan`, default: `copy`), and so is a lossless JPEG archive (`--jbrd-policy`, default: `copy`).
- A re-encode that does not come out smaller is replaced by a copy of the master (keep-smaller).
- Distance, effort and where the time goes: [the recompressor's page](README_jxl_recompressor.md#how-it-decides-what-to-do-with-each-file).

## JPEG or PNG for sharing

The transcoder decodes a master to a JPEG or a PNG. `--force-convert --decode` says "decode these JXLs to pixels", whatever they are; the wizard's tasks 4 and 5 pass the same two flags.

```powershell
# sRGB JPEGs, 2048 px on the long side, screen sharpening, quality 85
py jxl_jpeg_transcoder.py "D:\Photos\2025\Trip [final]\16B_JXL" --mode 1 --force-convert --decode `
     --to-srgb --resize-long 2048 --sharpen screen --quality 85 --sync

# 16-bit PNGs in the master's own colour space, full size
py jxl_jpeg_transcoder.py "D:\Photos\2025\Trip [final]\16B_JXL" --mode 1 --force-convert --decode --format png
```

- **JPEG quality** (`--quality`, default: `95`, setting `JPEG_DEFAULT_QUALITY`). A JPEG that goes through ImageMagick (a colour conversion, a resize or sharpening) is 4:2:0 below quality 90 and 4:4:4 from 90 up; a JPEG djxl writes directly (no conversion, no resize, no sharpening) is 4:4:4 at any quality.
- **PNG depth** (`--bit-depth`, 8 or 16). Without it a PNG takes the master's depth: 8 bits for an 8-bit master, otherwise `PNG_DEFAULT_BIT_DEPTH` (default: `16`). `--format jpeg --bit-depth 16` writes a PNG, since a JPEG has no 16 bits.
- **Profile.** Without a colour flag the copy keeps the master's own profile, embedded in the file ([colour conversion](#colour-conversion)).
- **Existing copies.** The transcoder skips an existing output unless you pass `--sync` (redo when the master is newer) or `--overwrite`; the wizard passes `--sync`.
- **A JXL that holds a JPEG archive** (a `jbrd` box) is decoded to pixels too with `--force-convert`; to get the original JPEG back, see [the JPEG archive guide](guide_jpeg_archive.md#get-the-original-jpeg-back).

Every option of the transcoder: [its page](README_jxl_jpeg_transcoder.md#colour-resize-and-sharpening).

## Colour conversion

| You want | Recompressor (JXL copy) | Transcoder (JPEG, PNG) |
|---|---|---|
| The master's own profile (ProPhoto, Adobe RGB, ...) | no flag | no flag |
| sRGB: the web, phones, most screens | `--output-icc sRGB` | `--to-srgb` (or `--icc-profile sRGB`) |
| Adobe RGB, when a lab or a printer asks for it | `--output-icc AdobeRGB` | `--icc-profile AdobeRGB` |
| A lab's or a paper's own RGB profile | `--output-icc "C:\ICC\lab.icc"` | `--icc-profile "C:\ICC\lab.icc"` |

- **Keeping the master's profile** is the faithful copy: every colour-managed program shows it right. A program that is not colour-managed (some phone galleries, many web pages) shows a wide-gamut file dull; that is what sRGB is for.
- **The conversion is made from the master's real profile**, relative colorimetric, with real ICC profiles (littleCMS). The recompressor's copy stays 16 bits. A JPEG or an 8-bit PNG is converted from 16 bits too: the master is decoded at 16 bits, converted, and rounded to 8 bits at the end.
- **A photo whose file has no profile is taken for sRGB**, also when the camera was set to Adobe RGB.
- **A grey master is never colour-converted** (an RGB profile on one channel is not valid): it is still resized and sharpened, and its recipe says `grey`.
- **Refused before the run** (exit 2): a profile file that does not exist, a CMYK or grey profile for the recompressor, and an input or scanner profile that has no way back (A2B tables, no B2A).
- **A colour-only copy is a copy too**: it records its recipe (`sRGB`, `AdobeRGB`, `icc-<12 characters of its MD5>`), never deletes the master, and is made again when the recipe changes ([what a re-run redoes](#what-a-re-run-redoes)).

How a master keeps its original profile, and why: [design notes](design_notes.md#the-original-icc-travels-in-the-xmp). Colours that look wrong in a viewer: [messages](messages.md#colours-look-wrong).

## Resize and sharpening

The same options in both scripts:

| Option | What it does |
|---|---|
| `--resize-long PX` | Long side in pixels, aspect kept |
| `--resize-short PX` | Short side in pixels |
| `--resize-percent P` | A percentage of the master's size. At most one of the three |
| `--allow-upscale` | Let a resize enlarge a smaller image (default: off; without it a smaller image keeps its size and the log says `Already smaller than the target`) |
| `--sharpen none\|screen\|print` | Output sharpening after the resize (default: `none`) |
| `--sharpen-sigma`, `--sharpen-gain`, `--sharpen-threshold` | Expert overrides of the preset; only with `screen` or `print` |

- The resize is Lanczos, in the image's own gamma-encoded space.
- Sharpening works on the lightness only (the Lab L channel), so it adds no colour fringes; a grey image is sharpened directly. `screen` and `print` were calibrated against Capture One's output-sharpening presets of the same names, in output pixels, so one preset suits any size ([the numbers](README_jxl_recompressor.md#resize-and-sharpening)).
- The sigma, gain and threshold overrides are not part of the recipe: after changing one, run once with `--overwrite`.
- A copy is made of the photo, never of a TIFF's thumbnail page or of a scanner's infrared page; a scanner's infrared channel is left out of every copy.
- A JPEG keeps the camera's orientation when its master came from a rotated JPEG ([rotated JPEGs](guide_jpeg_archive.md#rotated-jpegs)).

## Names and folders

Where a copy lands depends on the mode, as for every script ([modes.md](modes.md#folder-names-per-script)). The ones used most for copies:

| Mode | Recompressor (JXL) | Transcoder (JPEG, PNG) |
|---|---|---|
| 1 | `recompressed_jxl\` inside the folder | `recovered_jpeg\` inside the folder (PNGs too) |
| 3 | `JXL_recompressed\` inside each folder | `recovered_jpeg\` inside each folder |
| 6, 7 | `<marker>\16B_JXL_small\` (`--export-jxl-folder`) | `<marker>\JPEG_recovered\` (`--export-jpeg-folder`) |

- **Name the folder after the copy.** In modes 6 and 7 pass `--export-jxl-folder 16B_JXL_sRGB` or `--export-jpeg-folder JPG_phone`; in modes 1 and 3 the transcoder takes `--output-name JPG_web`. In the wizard, modes 6 and 7 ask for the folder name.
- **Name the file after its colour space.** `--rename-from` and `--rename-to` replace the first occurrence of a literal text in each file name, before the run plans (so the next sync finds the renamed copy):

  ```text
  master:  _EXPORT\16B_JXL\DSC_0013_ProPhoto.jxl
  copy:    _EXPORT\16B_JXL_sRGB\DSC_0013_sRGB.jxl      --rename-from ProPhoto --rename-to sRGB
  ```

  A name without the text is kept, with a warning. The rename is refused in place.
- **Two masters on one copy** (two `DSC_0001.jxl` in different folders, written flat) stop the run before anything is written (exit 2): [two files on one output](modes.md#two-files-on-one-output).
- **Recursive runs leave copies alone.** The recompressor never takes its own output folders as masters, and in mode 6 (and mode 7 without a subfolder) both scripts leave out every file marked as a copy ([what a recursive scan leaves out](README_jxl_recompressor.md#what-a-recursive-scan-leaves-out)).

## A copy never replaces a master

A copy with a colour conversion, a resize or sharpening is a **derivative**, and the scripts hold it to these rules (exit 2 when the command line asks otherwise):

- **Never in place.** The recompressor's modes 0 (without an output folder) and 8 are refused for a derivative: the copy would take the master's place. The wizard does not offer one there.
- **Never deletes.** `--delete-source` and `--delete-skipped` are refused with a derivative, and the wizard's `[D]` does not offer one.
- **Never taken for a master.** The copy drops `jxlphoto-src` and `jxlphoto-srcsum`, the marks that prove a master holds its TIFF, and carries `jxlphoto-derived:<recipe>` instead. A 2048 px JPEG can never make a later run delete the master or the TIFF ([the marks](metadata_written.md#derivatives)).
- **Never written over something that is not one of its own copies,** even with `--overwrite`: a file at the destination without the `jxlphoto-derived` mark (your own export, a master) is refused, so a copy folder pointed at the master folder by mistake destroys nothing.
- **Never written over your edits.** A JPEG or PNG retouched after it was exported is refused by the next run; `--overwrite` replaces it, with a WARNING naming it ([an export you edited](README_jxl_jpeg_transcoder.md#an-export-you-edited-is-not-written-over)). Exports made by v2.31.0 or older carry no record of their pixels and are not checked.

Plain copies without colour conversion, resize or sharpening follow the delete rules of their direction: a JPEG or an 8-bit PNG never deletes its master, a 16-bit PNG can, behind its checks ([what each conversion proves](guide_delete_safely.md#what-each-conversion-proves-before-it-deletes)). Why the encoder itself makes no copies: [design notes](design_notes.md#the-encoder-writes-masters-only).

## What a re-run redoes

With sync (the wizard's and the presets' default; the recompressor's default; `--sync` for the transcoder), a copy follows its master and its recipe:

| You change | JXL copy | JPEG / PNG copy |
|---|---|---|
| The master (its TIFF re-exported and archived again) | redone | redone |
| Colour, size, `none`/`screen`/`print` | redone | redone, for a copy with a colour conversion, a resize or sharpening |
| The distance, up or down | redone | n/a |
| The effort | redone if higher, kept if lower | n/a |
| JPEG quality, PNG depth | n/a | redone, for such a copy |
| Sharpening sigma, gain, threshold | kept | kept |
| Anything, on a plain JPEG or PNG export (no colour conversion, resize or sharpening) | n/a | kept: only a newer master counts |

- The recipe is in the file, for example `jxlphoto-derived:sRGB@long2048+screen/d1e7` for a JXL copy and `sRGB@long2048+screen/q85` for a JPEG. A part that an older copy does not carry is never compared.
- A JXL copy is made again for a new distance or effort (`--rederive-on-encode-change`, default: on); at the same distance a lower effort keeps it (`--rederive-on-lower-effort`, default: off), because it would spend a run on a larger file.
- After the masters are rebuilt, every master is newer than its copies, and the next sync makes them all again.
- A copy asked at the same distance as its master reads as "nothing to gain" and is skipped; the run ends with a warning saying how many got no copy this way. Ask for a coarser distance, or pass `--on-downgrade convert`.

The whole table, masters included: [what a re-run redoes](behavior_and_limitations.md#what-a-re-run-redoes).

## Recompress an archive smaller

When the disk runs short, the masters themselves can be taken to a coarser distance (from 0.1 to 1.0, say) in **one** generation of loss:

```powershell
# Try it first: nothing is written
py jxl_recompressor.py "D:\Archive" --mode 8 --distance 1.0 --dry-run

# Replace each master in place, once its re-encode is checked pixel by pixel
py jxl_recompressor.py "D:\Archive" --mode 8 --distance 1.0
```

- Modes 0 (without an output folder) and 8 replace the files in place, and ask first: type the current time (`HHMM`) for a lossy run. In the wizard, task 3 with mode 0 or 8 asks the same, and its review says so. Every other mode writes a new folder and keeps the masters.
- Each master is replaced only after its re-encode passed the pixel check (brightness and, for a lossy step, a PSNR floor that goes by the new distance: 32 dB up to `0.1`, 25 dB up to `0.25`, 22 dB up to `0.5`, 20 dB above; up to `0.25` also the worst part of 64 x 64 pixels) and the metadata check: a re-encode that leaves metadata out of its master keeps the original (`REPLACE HELD, source kept`; `GROUP HELD IN PLACE` holds a whole multi-page document); a multi-page document is replaced whole or not at all ([in place](README_jxl_recompressor.md#in-place)).
- **The generation guard.** Each lossy re-encode costs a little quality on top of the distance (measured: about 0.2 to 0.6 dB of PSNR per extra generation), and a chain of small steps ends far below one direct encode. Every JXL records its encodes (`gen=1 | cjxl d=0.1 e=7`, [the encode record](metadata_written.md#the-encode-record)).
- The first recompression of a master is expected. From the second lossy one on (`gen=2` or more, or a master that came from a JPEG or another lossy file), `--on-regeneration` decides (default: `ask`; an unattended run reads it as *skip*).
- In the wizard the same rule is the "Recompressed before" row, which starts at `copy` (the wizard cannot ask during a run): such a master is copied as it is. Set the row to `convert` on the review screen when you do want another lossy generation.
- Film scans and JPEG archives are copied, not re-encoded, as for [a lighter copy](#a-lighter-16-bit-jxl-copy).

## Recipes

These are the everyday copies of a library laid out as `<event>\_EXPORT\16B_JXL\` (masters made by the encoder in mode 7). Each line is one command; save each as a preset in the wizard (`[s]` on the review, for instance as "PHONE COPIES"), or put the three steps in one [folder list](README_manifest.md#7-a-whole-library-end-to-end-masters-a-16-bit-srgb-copy-phone-jpegs).

```powershell
# 1. A light 16-bit sRGB JXL of every master (d=0.7 keeps the grain texture)
py jxl_recompressor.py "D:\Photos\2025" --mode 7 --export-subfolder 16B_JXL --export-jxl-folder 16B_JXL_sRGB `
     --output-icc sRGB --distance 0.7 --sync --rename-from ProPhoto --rename-to sRGB

# 2. Phone JPEGs: sRGB, 2048 px, screen sharpening, quality 80
py jxl_jpeg_transcoder.py "D:\Photos\2025" --mode 7 --export-subfolder 16B_JXL --export-jpeg-folder JPG_phone `
     --force-convert --decode --format jpeg --to-srgb --resize-long 2048 --sharpen screen --quality 80 --sync `
     --rename-from ProPhoto --rename-to sRGB

# 3. A web JXL, 4000 px, sRGB, sharpened for screens
py jxl_recompressor.py "D:\Photos\2025" --mode 7 --export-subfolder 16B_JXL --export-jxl-folder 16B_JXL_4k `
     --output-icc sRGB --resize-long 4000 --sharpen screen --distance 1.0 --sync

# 4. 16-bit Adobe RGB PNGs for a print lab, full size, print sharpening
py jxl_jpeg_transcoder.py "D:\Photos\2025\Wedding [final]\_EXPORT\16B_JXL" --mode 1 --output-name PNG_lab `
     --force-convert --decode --format png --icc-profile AdobeRGB --sharpen print
```

- Run each with `--dry-run` first: it lists every copy it would make (`DERIVE (<recipe>)`) and writes nothing.
- Run them again whenever you like: with `--sync` only new or changed masters, and changed recipes, cost time.
- Which distance for which use, measured: [file sizes](file_sizes.md). Scheduling the presets: [automation](automation.md#run-a-preset-without-the-menu).

### When something goes wrong

- **Exit 2 before any file**: the command line asks for something a copy never does (a delete, in place), names a profile file that is not there, or gives two resize options. The message says which.
- **`REFUSED` at a destination**: a file there is not one of this recipe's copies (your own export, a master, an export you retouched). Move it, or write the copies to another folder.
- **A folder stays empty, with a warning about copies that got none**: the copy was asked at the master's own distance ([what a re-run redoes](#what-a-re-run-redoes)).
- **Colours look dull** in one program and right in another: that program ignores the profile. Make an sRGB copy for it ([colours look wrong](messages.md#colours-look-wrong)).
- **A master was not replaced (`REPLACE HELD`, `GROUP HELD IN PLACE`)**: the re-encode would have left metadata out of it, or a page of its document did not convert. The new file is dropped and the master stays as it was ([the messages](messages.md#metadata-check-n-differences-in-the-log)).
- **A JXL master whose maker notes ExifTool cannot parse is an error** when the copy needs ExifTool to edit its EXIF; `--exiftool-ignore-minor` carries the note over unchecked (refused in place and with a delete) ([the recompressor's options](README_jxl_recompressor.md#deleting-and-checking)).

## Every option

- The recompressor, every option and setting: [README_jxl_recompressor.md](README_jxl_recompressor.md), and its rules for derivatives: [Derivatives](README_jxl_recompressor.md#derivatives-colour-conversion-resize-and-sharpening).
- The transcoder: [README_jxl_jpeg_transcoder.md](README_jxl_jpeg_transcoder.md).
- Every setting and flag of the four scripts, with its default: [settings.md](settings.md#resize-and-sharpening).
- Folder names per mode: [modes.md](modes.md).

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

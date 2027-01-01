# Delete the originals safely

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

*This page is about the menu and the scripts. Using the window? [Find by task](README.md#i-want-to) leads to its pages.*

Every script can delete its sources once their outputs are written: the TIFFs after archiving them, the JPEGs after a lossless archive, the JXLs after a decode or a recompression. This page says what each conversion proves before it deletes, what is never deleted, how the confirmation works, and what to do when a run was stopped. It is the one place for those rules; the script pages give their own details and link here.

**On this page:** [In short](#in-short) · [What is proven](#what-each-conversion-proves-before-it-deletes) · [What is never deleted](#what-is-never-deleted) · [An interrupted archive](#finishing-an-interrupted-archive) · [Imperfect outputs](#the-list-of-imperfect-outputs) · [The confirmation](#the-confirmation) · [In the menu](#in-the-wizard) · [Originals set aside](#the-folder-jxl-photo-set-aside) · [On a schedule](#in-a-manifest-or-a-scheduled-run) · [Stopping](#stopping-a-run) · [What the checks cost](#what-the-checks-cost) · [If a check fails](#if-a-check-fails)

## In short

- **Nothing is deleted unless you ask:** `--delete-source` on the command line (default: off), or `[D]` in the wizard's mode step. Every mode can delete; the mode only decides where the outputs go.
- **Each source is judged on its own, after its output is written.** The output must be at its final place, readable and checked; what "checked" means depends on the direction ([the table](#what-each-conversion-proves-before-it-deletes)). For lossless runs the check proves the output identical: the same pixels, or the same JPEG bytes. For lossy runs it proves the same picture or the right file, not identical pixels: it catches a black, wrong or partly wrong image, not a few changed pixels.
- **When a check cannot tell, the source stays.** A failed or impossible check is a `KEEP` line in the log, never a delete.
- **The metadata comes along too.** Every output is read back and compared with its source, tag by tag: a source whose output leaves something out is kept, and a difference nobody expected is the file's error ([below](#what-is-never-deleted)). An encode that writes no metadata on purpose (the encoder's `--strip`) never deletes: `--strip` with `--delete-source` is refused (exit 2).
- **You confirm before the run starts:** `yes`, or the current time as four digits for a lossy or riskier run. A dry run never asks and never deletes.
- **Try it with `--dry-run` first.** It lists what would be written and how many sources would be deleted.

```powershell
py jxl_tiff_encoder.py "D:\Photos\2025" --mode 6 --delete-source --dry-run
```

## What each conversion proves before it deletes

Every row also needs what all of them share: the output is at its final place (a move out of the staging folder succeeded; a copy to another drive was compared with the staged file), it is flushed to the disk, the source has not changed since the run read it, no Ctrl+C came, every JXL the gate decodes or relies on matches its integrity record when it has one, and the output carries its source's metadata: the metadata check found nothing left out and nothing unexpected ([below](#what-is-never-deleted)). Then:

| Direction (script) | Deleted | What is proven first |
|---|---|---|
| TIFF → JXL, lossless: `d=0`, and film scans and 8-bit TIFFs by default (encoder) | the TIFF | Every page has its JXL (except pages marked as previews that the run leaves out: Capture One's, or all of them with `--thumbnail-mode exclude`; they do not hold the TIFF back) and each JXL is a whole file; each page is decoded and is **pixel-identical** to the TIFF page |
| TIFF → JXL, lossy, up to distance 0.1 (encoder) | the TIFF | The same, but the decoded page must be **the same picture**: mean brightness between 0.7 and about 1.43 times the TIFF's (`VERIFY_LOSSY_MIN_MEAN_RATIO`, default `0.7`) and a PSNR floor that goes by the distance: 32 dB up to 0.1, 25 dB up to 0.25, 22 dB up to 0.5, 20 dB above (`VERIFY_LOSSY_MIN_PSNR`, default `20.0`, is the lowest). It compares the brightness, the error of the whole picture and, up to distance 0.25, that of its worst part (64 x 64 pixels: 23 dB up to distance 0.1, 21 dB up to 0.25). It catches a black or wrong image and nearly every part that is black, white or grey; a part whose detail is gone or which moved by a few pixels can pass, and so can a few changed pixels. For a proof of every pixel use distance 0. |
| TIFF → JXL above distance 0.1 (encoder) | nothing | The JXL is written; the TIFF is kept (`MASTER_MAX_DISTANCE`, default `0.1`): such a JXL is a smaller copy, not an archive. A distance below what the installed cjxl can encode (0.05 from libjxl 0.12) counts as that one, for a new page and for an existing master's record alike (`d=0.01` and `d=0.05` are one encode there) |
| TIFF → JXL with `--strip` (encoder) | never | The JXL holds none of the TIFF's EXIF, XMP, IPTC or GPS, so it is not a copy of the TIFF: `--strip` (or `STRIP_METADATA = True`) with `--delete-source` is refused (exit 2), and the wizard does not offer both |
| JXL → TIFF (decoder) | the JXL (every JXL of a split multi-page TIFF) | The TIFF's structure is whole (every strip inside the file, every Deflate strip inflates whole), every page reads back **with the pixels the run decoded** (compared after the write, in the same run); it is a full decode (not a reduced one: see the list below); every page of a split is there |
| JPEG → JXL, lossless (transcoder) | the JPEG | The JXL holds the JPEG reconstruction data, and a real `djxl --reconstruct_jpeg` gives the JPEG back **byte for byte** (djxl 0.12 or newer, else the JPEG is kept); the JPEG's line is in `checksums.md5` (`DELETE_SOURCE_REQUIRE_MD5`, default `True`) |
| JXL → the original JPEG, bit-exact recovery (transcoder) | the JXL | The rebuilt JPEG's MD5 matched its line in `checksums.md5` **in this run**. djxl finishing without an error is not enough |
| JPEG or PNG → JXL, lossy (transcoder, `--force-convert`) | the JPEG or PNG | The JPEG or PNG was **whole** before the encode (a damaged or cut one is an `ERROR` and nothing is written); the JXL is a whole file; it is decoded and compared with the source, turned upright: **the same picture** (the brightness floor above, and a PSNR of at least 25 dB, the transcoder's `VERIFY_LOSSY_MIN_PSNR`, or 18 dB above distance 1; the worst part as above; a JXL this run wrote below it is the file's `ERROR`), and **pixel-identical** when the JXL is lossless (a PNG at `--distance 0`), a JXL that keeps the source's profile as a lossy ICC blob after its decode is converted to that profile; the JPEG or PNG held nothing the JXL leaves out (below). Without numpy and imagecodecs the source is kept |
| JXL → 16-bit PNG (transcoder) | the JXL | The PNG is a whole file written by this run (every chunk's CRC checked, its image data inflated whole), its image data is the one the run recorded when it wrote it, its pixels are **identical** to the JXL's decode, it has the JXL's own colour profile, and the JXL holds nothing a PNG cannot (below) |
| JXL → JPEG, JXL → 8-bit PNG (transcoder) | never | Not a copy of the master: `--force-convert --decode` with `--delete-source` is refused (exit 2), and auto mode keeps each such JXL |
| JXL → JXL, re-encoded (recompressor) | the source JXL, or replaced in place | Both files are decoded and compared: **pixel-identical** when both are lossless, the same brightness and PSNR floors as above otherwise. A copy made as it is (a JPEG archive, a file that cannot gain) has the source's size and MD5. A multi-page document goes all at once or not at all |
| A copy with another profile, size or sharpening (recompressor, transcoder) | never | A derivative is not a copy: with `--delete-source` the run is refused (exit 2) |

One exception on the convert path of the transcoder: `--force-convert --distance 0` on a JPEG writes the same lossless archive as a transcode and is proven by a reconstruction like it (its bytes, not its pixels). A JPEG has no checksum: a bit changed, or a few bytes removed, inside its image data that every decoder accepts is not found, and the JXL then holds the picture the JPEG holds ([limits](behavior_and_limitations.md#a-damaged-jpeg-or-png-is-an-error-never-converted-or-deleted)).

The pixel checks are `VERIFY_ROUNDTRIP` (default: `True`) in the encoder and the recompressor. It is a safety setting: the settings file never turns it off, and no flag does either. Each script's own page has the full list of its checks: [the decoder](README_jxl_tiff_decoder.md#about---delete-source), [the transcoder](README_jxl_jpeg_transcoder.md#what-this-script-proves-before-it-deletes), [the recompressor](README_jxl_recompressor.md#deleting-the-originals).

## What is never deleted

A source in this list is kept with a `KEEP` (or `KEPT`) line that names the reason. It is not an error: the run ends normally, and the summary counts it (`kept by a gate`).

**TIFFs (encoder)**
- A **damaged or cut-short TIFF**: a strip missing or past the end of the file, a Deflate strip that does not inflate whole, a chain of pages cut. It is an `ERROR` and nothing is written for it (exit 1), so it is never deleted.
- A TIFF encoded above distance 0.1 ([above distance 0.1](behavior_and_limitations.md#above-distance-01---delete-source-keeps-the-tiff)).
- A TIFF with a page the run left out (`--multipage-mode ignore` or `skip`; pages marked as previews that the run leaves out do not hold it back), or with Photoshop layers, images in SubIFDs or a private tag too large to carry: the JXL does not hold them ([what a JXL cannot hold](behavior_and_limitations.md#what-a-jxl-cannot-hold)). No flag releases it.
- A TIFF with Photoshop image resources (tag 34377) larger than 64 MB (`PRIVATE_TAG_BOX_MAX_BYTES`) or stored in a type other than bytes, or with DNG private data (tag 50740): left out of the JXL. A block up to 64 MB, and a private tag over 4 KB, ride in the master's tag box: the delete first checks that the box holds them as the TIFF does and agrees with the master's `jxlphoto-tagbox` mark (a box missing, unreadable, different, or without its mark, or a mark with no box, on any page, keeps the TIFF), and the decoder keeps a JXL whose box and mark do not agree or whose TIFF does not hold them on that JXL's own page. A recompression whose new file does not hold the same box and mark is that file's error: nothing is replaced or deleted. The run names them per file, with or without a delete.
- A TIFF with a camera maker note ExifTool cannot read: the JXL holds it as stored, but a decode may not give it back. A note that another program moved without mending its offsets counts too, although its decode may work. Only the encode finds it: a dry run does not say it. One with rows of picture below the last one its header names (an uncompressed strip that is too long; the rows a compressed strip hides are not found).
- A TIFF, JPEG, PNG or JXL whose output name **another photo** holds: both files stay, exit 1 ([another photo of the same name](behavior_and_limitations.md#another-photo-of-the-same-name)).
- A TIFF whose layers, SubIFDs or private data could not be checked (the read failed): kept as if it held them.
- A TIFF whose marks could not be read during the run (its JXL then lacks the record only the TIFF can give).

**JXLs decoded to a TIFF or a PNG (decoder, transcoder)**
- A **reduced decode**: `--depth 8` from a deeper page, `--matrix`, `--basic` with another profile than the master's, a scanner profile stored as a lossy blob (the colours are an approximation), a later page whose maker note could not come back (`Not carried into the TIFF`). A later run keeps the JXL too: the TIFF records it ([a reduced decode](behavior_and_limitations.md#a-reduced-decode-never-deletes-its-master-in-a-later-run-either)). Nor does the way back delete anything: a reduced TIFF or a JPEG/PNG export beside its JXL is refused by the run that would encode it over that JXL, and both files stay ([a copy never replaces its JXL](behavior_and_limitations.md#a-copy-made-from-a-jxl-never-replaces-it)).
- A JXL with floating-point or deeper-than-16-bit samples, or an animation decoded to a TIFF ([details](behavior_and_limitations.md#a-float-deeper-than-16-bit-or-animated-jxl-is-not-deleted-by-a-decode)).
- A **lossless JPEG archive** decoded by its pixels, to a TIFF or a PNG: only the bit-exact recovery of the JPEG deletes it.
- A multi-page split with a page missing (the decoder's `--allow-incomplete-groups`, default off, releases it when the page is gone for good), and the thumbnail JXLs left out by `--thumbnail-handling ignore`.
- A JXL decoded to a JPEG or an 8-bit PNG ([why](behavior_and_limitations.md#a-jpeg-or-8-bit-png-made-from-a-jxl-never-deletes-it)).
- A JXL decoded to a 16-bit PNG when it is one page of a multi-page TIFF, a film scan with an infrared channel, a master carrying TIFF tags a PNG cannot hold (as tokens or in its tag box), or when the PNG has another profile ([details](behavior_and_limitations.md#a-jxl--16-bit-png-keeps-a-page-of-a-multi-page-tiff-and-a-scan-with-infrared)).
- An **export you may have edited**: a PNG that already existed (not written by this run) never deletes its JXL.
- A 16-bit PNG export that is not whole (a chunk whose CRC fails, image data that does not inflate whole), whose image data is not the one the run wrote, or whose pixels are not the JXL's.

**JPEGs and PNGs converted to JXL (transcoder)**
- A **damaged or cut-short JPEG or PNG** converted with `--force-convert` (a pixel encode): a PNG chunk whose CRC fails, image data that does not inflate whole, a JPEG without the end of its image or that libjpeg reads with "Corrupt JPEG data". It is an `ERROR` and nothing is written for it (exit 1), so it is never deleted.
- A JPEG or PNG whose JXL is **not the same picture** when decoded, or that **could not be compared**: numpy or imagecodecs missing, a CMYK JPEG, a lossy ICC blob whose decode could not be converted to the source's profile. The `KEEP` line says which.
- A JPEG converted lossy that holds a **segment the JXL does not carry** (in its header or between its scans): a comment (`COM`), JUMBF/C2PA, FLIR, GoPro or FlashPix data, a vendor's own APP segment (any the toolkit does not know), Photoshop resources other than IPTC (a resolution resource that says what the EXIF says does not count), or a Photoshop block that cannot be read whole; an empty comment or APP11 segment and Photoshop's Save for Web block (`Ducky`) holding only its quality setting do not count ([what is left out](behavior_and_limitations.md#what-a-lossy-jpeg-or-png--jxl-leaves-out)). The run names them per file, with or without a delete.
- A PNG converted to JXL that holds a **chunk the JXL does not carry** (a private or unknown chunk, data after its end, or more than 4 KB of `pHYs`, `tIME`, `sBIT`, `bKGD` and text chunks, which ride as markers up to that size), or whose chunks cannot be read to the end.
- A JXL made from a PNG whose 16-bit PNG export does not hold again every chunk the JXL carries of that PNG (`KEEP (the PNG does not hold every chunk ...)`).

**JPEGs and JPEG archives (transcoder)**
- A JPEG with an **HDR gain map** (phones' Ultra HDR, Apple's), a **Motion Photo**, or other data after the picture, converted lossy: the JXL holds the picture only. A camera's previews do not hold it back: images its MPF index calls "Large Thumbnail" (each a complete JPEG inside the file, smaller than the picture), or appended images smaller than the picture that no XMP announces; any other image an MPF index lists (a stereo pair, a depth map), or an index that cannot be read, does ([gain maps](behavior_and_limitations.md#a-jpeg-with-an-hdr-gain-map-converted-lossy-to-jxl)). The lossless archive keeps the whole file and deletes as usual; a JPEG with more than 4.26 MB after its picture cannot be archived at all and is never deleted ([phone photos](guide_jpeg_archive.md#phone-photos)).
- A JPEG whose archive does not rebuild it byte for byte, or whose check cannot run (djxl older than 0.12).
- A JXL archive recovered to its JPEG without a `checksums.md5` line to compare with, with `--no-verify`, or recovered from a repaired copy (`--auto-repair-jbrd`) ([the checksum file](guide_jpeg_archive.md#the-checksum-file)).

**In every script**
- A source whose output **leaves metadata out**: the metadata check, which reads the output back and compares it with its source tag by tag (EXIF, XMP, IPTC, the maker note, the ICC profile, the TIFF tags carried), found something the output cannot hold (a JPEG's comment, an XMP copied field by field, a private TIFF tag over the tag box's limit, an EXIF that cannot be read tag by tag). The line says `KEEP source (its JXL leaves metadata out: ...)`, `KEEP (its output leaves metadata out: ...)` or `KEPT ... the TIFF leaves metadata out`; a recompression in place keeps the original (`REPLACE HELD, source kept`, `GROUP HELD IN PLACE`). An existing output (`--delete-skipped`) is checked as it is: if it leaves something out, or differs in a way nobody expected, its source is kept (it is not this run's error). An output an older version wrote, before that route wrote the EXIF as stored, is not held back for what that version's ExifTool copy changed without changing a value (the tags ExifTool calls mandatory, a fraction written with other numbers for the same value, a SHORT for a LONG, a GPS position written in seconds, a text without its trailing spaces); anything else, a tag lost included, keeps its source. In an output this run wrote, a difference the check did not expect is the file's `ERROR` (exit 1) and nothing takes the final name ([the messages](messages.md#metadata-check-n-differences-in-the-log)).
- A source changed during the run (re-exported, saved over), or whose output changed after the run wrote it ([details](behavior_and_limitations.md#a-file-changed-during-a-run-is-never-deleted-or-written-over-on-an-older-judgement)).
- A source whose output stayed in the staging folder because the move failed ([details](behavior_and_limitations.md#a-move-out-of-staging-that-fails-is-an-error)).
- The source of a derivative (another profile, size or sharpening).
- Every source not yet deleted when Ctrl+C was pressed ([stopping a run](#stopping-a-run)).
- In the recompressor, every page of a multi-page document when one page fails, and every source of the run when the group marks could not be read (exit 1).
- A JXL whose **integrity record** names other picture data than the file holds (a bit changed on the disk since it was written, in the picture data or in the record, or another program, or a version before v2.31.1, re-encoded it), or whose record cannot be checked: nothing is decoded from it, it is never replaced in place, and it proves nothing. As the source of a decode or a recompression it is an `ERROR` (exit 1); as an existing output (`--delete-skipped`, adoption) its source is kept with a `KEEP` line. A JXL written before v2.31.1 has no record and is used as before; a line at the end of the run counts them ([the record](metadata_written.md#markers-in-xmp-dcrelation)).

## Finishing an interrupted archive

A source whose output already exists is reported as `SKIP`, and a skip keeps its source: a skip only means "a file with that name exists and is not older". So an archive stopped between the conversion and the delete (a locked file, a run you interrupted) would keep those sources for ever.

`--delete-skipped` (default: off), together with `--delete-source`, finishes it. Run the same command again with both:

```powershell
py jxl_tiff_encoder.py "D:\Photos\2025" --mode 6 --delete-source --delete-skipped --dry-run
py jxl_tiff_encoder.py "D:\Photos\2025" --mode 6 --delete-source --delete-skipped
```

The existing output is never trusted for its date. It must prove itself as a fresh one does, plus its origin:

- **A master (encoder):** its marks name this TIFF and the TIFF's current bytes, its record shows a distance of 0.1 or less, and it passes the pixel check.
- **A decoded TIFF (decoder):** its marks name these JXLs and their current bytes, it was not edited since the decode, and it is not a reduced decode.
- **A JPEG archive (transcoder):** the JPEG's MD5 matches the line `checksums.md5` keeps for that archive; an archive without its line is accepted when a real reconstruction gives this JPEG back.
- **A lossy JXL (transcoder):** its marks name this JPEG or PNG and its bytes. In the wizard this asks a second confirmation (default: no), since a mark names the file, not its pixels.
- **A re-encoded JXL (recompressor):** its marks match the source's, and it passes the pixel check; a verbatim copy, its MD5.

Such a delete is logged `DELETED source (already archived)`. `--delete-skipped` alone does nothing, with a warning. An archive made before the toolkit wrote its marks proves nothing and keeps its sources; the encoder's `--provenance adopt` checks each unmarked JXL against its TIFF and stamps it, so the next run can finish the job, provided the JXL also holds the TIFF's metadata: an existing output is read back and compared with its TIFF like a new one, so a master that never carried the TIFF's EXIF (a plain `cjxl` file adopted this way) keeps its TIFF (`KEEP source (its existing output ...: metadata left out` or `unexpected`) ([the encoder's options](README_jxl_tiff_encoder.md#existing-outputs-and-re-runs)).

## The list of imperfect outputs

Every photo that did not become a perfect output is named, whether the run deletes or not: its class, the reason (the words the log already says), its output and what was done. A photo is perfect when its pixels and its metadata were checked and nothing of it was left out. The classes:

| Class | What it means | Run again? |
|---|---|---|
| `picture_left_out` | the output is written, but part of the picture is not in it (layers, pages, SubIFD images, an HDR gain map, a Motion Photo's video); the source is kept | no: this route cannot carry it |
| `metadata_left_out` | the output is written and its picture is whole; a piece of metadata is not in it; the source is kept | no: this route cannot carry it |
| `metadata_unexpected` | no output: the metadata check found a difference no rule expects (please report it) | report it |
| `pixels` | the pixel check failed, or could not be made; the source is kept | yes |
| `damaged` | not converted: the source is damaged or cut short | not with this version |
| `unsupported` | not converted: this kind of file is not supported | not with this version |
| `environment` | a tool, the disk or the system failed, the run was stopped, or the source could not be deleted | yes |
| `safety_gate` | the photo is fine; a safety rule kept it or refused to write (the reason says what to do) | with another option |
| `policy` | a rule chosen for this run (the recompressor's policies, `--multipage-mode skip`), or no gain | with another option |
| `not_verified` | an up-to-date JXL whose marks could not be read (a damaged box): whether it left something out is not known | check the JXL |

The thumbnail page of a Capture One export that the encoder leaves out by design is not on the list (it stays a count). The list shows in five places:

- **At the end of the run**, on screen and in the log: `Not a perfect JXL (N):`, then each class with the first ten names and their reasons (WARNING lines).
- **In `--summary-json`** and in a serve answer: the key `not_perfect` ([Summary for programs](automation.md#summary-for-programs)).
- **In the wizard's summary** of a folder list: `NOT A PERFECT OUTPUT (N):`, by class; the combined log holds all of them.
- **In the destination folder**: `jxlphoto_not_perfect.txt`, one line per photo of that folder (`class | source | output | what was done | reason`). Each run rewrites the lines of the photos it handled; a line goes when its photo becomes a perfect output or no longer exists, and the file goes when no line is left. A file of that name another program wrote is never touched. Never in a dry run, never in a serve job (its answer holds the list).
- **In the JXL itself**, for the two classes whose output is written: the mark `jxlphoto-leftout:picture:<what>` or `jxlphoto-leftout:metadata:<what>` ([the mark](metadata_written.md#markers-in-xmp-dcrelation)). A later run (`--sync` included) that finds the JXL up to date lists it again from the mark.

**A dry run** (`--dry-run`) lists what the real run decides by reading the source before it writes: what a conversion cannot carry (layers, pages, a gain map, a segment or chunk, and the encoder's EXIF tags its block cannot hold), a TIFF the encoder refuses by its header (CMYK, palette, MINISWHITE, Lab or YCbCr, planar-separate, a channel count, float or a depth other than 8 or 16 bits), the marks of up-to-date outputs, a policy skip (an unattended `ask` included: it is a skip), a refusal (as a `safety_gate` entry; the old `failures` key of a dry run stays as it was). What only a write can find is not in it: an error of cjxl, djxl or ExifTool (a file cjxl cannot read, "Getting pixel data failed"), a source the encode finds damaged or cut, a pixel check that fails, a metadata difference found when the output is read back.

The exit codes do not change: a photo kept by a gate still ends the run with `0`.

**Sending the original** (`--on-imperfect complete` or `all`, the encoder and the transcoder's JPEG/PNG to JXL) copies the original of an imperfect photo into its JXL's folder, in a run that deletes too: the gates keep its source (an imperfect JXL never deletes its source). Never over a file, never for a photo a safety rule, a policy or the environment kept. **`--move-originals`** (the TIFF encoder; the wizard's `[m]` on *Imperfect photos*, with `[D]`) then deletes the source of the copy, once the photo's JXL passed its pixel check and, under the record's lock, the copy and the photo were read whole, held so that nothing else can change them, and found the same bytes as the record; any doubt keeps it. [Copied or moved](guide_complete_destination.md#copied-or-moved).

## The confirmation

Before a run that deletes, or a recompression in place, the script asks once, and only when its plan can actually delete something (a re-run with nothing left to delete does not ask):

| Script | Asks you to type |
|---|---|
| Encoder | `yes` when every file of the run is lossless; the current time as `HHMM` when any is lossy |
| Decoder | the current time, always |
| Transcoder | `yes` for the lossless archive and its bit-exact recovery (and a PNG at distance 0); the current time for a lossy conversion and a decode to PNG |
| Recompressor | `yes` at distance 0, the current time above it; the same question before a replacement in place |
| Wizard | the current time, for every job that deletes or replaces in place |

The time is shown on the screen (`Current time: 14:37 -> to confirm, type: 1437`): typing four digits on purpose is the point, and it cannot be answered by a script. Anything else, or a run with no terminal to answer in, cancels: exit code 3, nothing written, nothing deleted.

`--delete-confirm-off` (setting `DELETE_CONFIRM`, default: `True`) removes the question and nothing else: every check above still runs. It exists for a program that has already asked its own user; the wizard passes it after asking you for the time. `--no-overwrite-guard` together with a delete is refused (exit 2).

## In the wizard

`[D]` in the mode step ("Convert and DELETE the originals") picks the layout and arms the delete. It asks, in order: a plain yes/no (default no), the layout, the consequence with the file count ("N TIFF file(s) under ... will be converted ... and then DELETED"; the question that catches a wrong folder), whether to also delete sources already converted by an earlier run ([finishing an interrupted archive](#finishing-an-interrupted-archive)), and, in the modes that drop the folder structure, how an existing output is matched to its source. Then the review, `[d]` for a dry run, and `[r]`, which asks for the current time.

The wizard refuses a job that would delete after a JPEG export or an 8-bit PNG, or that makes a derivative, before asking for the time. A `--delete-source` typed in the expert flags, or `DELETE_SOURCE = True` at the top of a script, is a delete too: the same questions, the same refusals. Every question of `[D]`, and what the red line says per task: [the wizard's `[D]`](README_jxl_tools.md#d--convert-verify-then-delete-the-originals).

## The folder `jxl-photo set aside`

The window of jxl-photo can free space in two steps. In the first one each original that proves itself against its JXL is **renamed, on the same drive**, into

```
D:\jxl-photo set aside\2026-12-23 14-37\<the path the photo had on D:>
```

For photos in your own Windows folder (`C:\Users\<you>\Pictures`), the folder lies in there instead. Nothing is deleted in this step, and the window can put the photos back. A file at the old place is never written over: then the original stays in the folder and is named. So is every file whose old place nothing tells.

- **What went in was proven at that moment**, by the checks of [the table above](#what-each-conversion-proves-before-it-deletes): a TIFF against its JXL's pixels, a JPEG byte for byte. A photo that did not pass stayed where it was. So does a TIFF whose lossy JXL was made before v2.31.1: that JXL can't prove how it was encoded; made again, it can.
- **A folder `<date and time> older JXLs, keep` is another matter.** It holds the JXLs that made room for a newer export ([`--new-export replace`](behavior_and_limitations.md#a-jpeg-exported-again)), never originals. Each of them is the only file that still gives the older JPEG back: keep the folder as long as you may want the export before.
- **The space is free only when the originals in the dated folders are deleted.** You can do that in Explorer, one date at a time; the ones named `older JXLs, keep` are not part of it. Or let jxl-photo do it, which checks every photo once more: [deleting them for good](#deleting-for-good-what-was-set-aside).
- **The names are free then, the JXLs are not.** When a scanner starts again at 0001, the new scan is not converted over the older one's JXL: both stay, and the run names it ([the rule](behavior_and_limitations.md#another-photo-of-the-same-name)). Give the new scans other names or another folder. The journal is what tells: leave it in the dated folder when you delete the photos by hand.
- **`jxlphoto_set_aside.jsonl` in it is the journal:** for each photo its old place, its SHA-256 and its JXLs. Keep it beside the photos: without it the window cannot put them back, only name them. The path of a photo below the dated folder is the one it had on the drive, so you can move it back by hand.
- **A photo you changed in there** comes back too, and is named as changed, unless its size and its date are what they were: then it comes back without a word.
- **Every search for photos passes over this folder**, in the scripts and in the wizard, and says how many files it passed over. A photo in there is never converted a second time. It is the journal that counts: a folder of that name without one, or photos of your own that lie beside the dated folder, are searched as any other.
- **A backup of the whole drive would copy it too.** Leave the folder out if you do not want that.
- **Photos in a cloud folder** (OneDrive, Dropbox, Google Drive) are refused: taking them out would delete them in the cloud and on your other devices.

### Deleting for good what was set aside

This is the second step, later and on your word: the originals of **one** dated folder, after jxl-photo has shown which of them may go and you have typed how many. It never happens by itself: not after some days, not in a job, a preset or a scheduled task.

- **They are deleted for good, never into the Recycle Bin**, on any drive. The Bin is no safety net here: on a network drive and with long paths Windows deletes at once and says nothing. Keep a backup of the JXLs, and make it before this step.
- **Each photo is proven again right before it goes**, against its JXL as it is at that moment, by the checks of [the table above](#what-each-conversion-proves-before-it-deletes): a TIFF against the decoded pixels, a JPEG byte for byte. What the journal says of the first step is no proof.
- **A photo stays, and is named,** when its JXL is gone, moved, damaged, changed since you were shown the list, or made from a newer export; when a page of a scan has no JXL any more; when a lossy JXL has no integrity record; when you changed the photo in the folder, when it is write-protected or open in another program; and whenever something cannot be read.
- **A TIFF whose JXL you rated, titled or tagged since stays too.** That JXL no longer holds the same data as the TIFF, so it is no proof of it any more. JPEGs are not touched by this: the JPEG is still rebuilt byte for byte.
- **A whole folder is refused** when its journal is missing or damaged; when the journal does not say that the folder holds originals, or a later version wrote it; when the folder was moved to another place or another drive; when a second journal lies in it; and **when any `.jxl` is found in it, however deep** (a folder inside it that cannot be looked into is named, and nothing in there is touched). No original is a JXL: it came from elsewhere, perhaps from a folder `older JXLs, keep` that was put together with this one in Explorer, and it may be the only file that gives an older JPEG back. Take it out, and the rest can be deleted. You can still put the photos back, or delete by hand.
- **Two folders of originals put together** in Explorer, with one journal left: the photos of that journal can go, each one of the other folder stays and is named.
- **Everything else in the folder stays:** a file you put there, a sidecar, a folder of yours. The journal stays too: it says what was deleted, when, and which JXL proved it.
- **Stopped in the middle?** Each photo is whole in the folder, or deleted with its proven JXL in the library. Look again: it shows what is left. The photo in hand at that moment can end up as "could not be told", when it is found nowhere: the program had begun to delete it and could not write down the end.

## In a manifest or a scheduled run

- **A folder list (manifest)** with delete on asks the delete questions once, for every row, and the time once, when it runs. A row that cannot delete (a derivative) refuses the whole list before anything runs ([deleting originals from a manifest](README_manifest.md#deleting-originals-from-a-manifest)).
- **A preset that deletes is refused unattended**, in any mode (exit 2, nothing started): the confirmation is a typed time, and a scheduled task must not delete originals on its own. So is a preset that recompresses in place ([run a preset without the menu](automation.md#run-a-preset-without-the-menu)).
- **A script started with no terminal** (Task Scheduler, another program) and `--delete-source` is cancelled at the confirmation: exit 3, nothing deleted. With `--delete-confirm-off` it would delete without asking; do that only from a program that asked its user first.
- **Serve mode never deletes:** it exits 2 before the first job when asked to ([serve mode](automation.md#serve-mode)).

A pattern that works: schedule the sync without a delete, look at the log, and delete by hand once in a while with `--delete-source --delete-skipped`, from the menu.

## Stopping a run

- **Ctrl+C once:** no new file starts, the files in progress finish, **nothing is deleted after the press**, the summary is printed, exit code 130. In the decoder and the recompressor, a multi-page document whose deletes had begun is finished first.
- **Ctrl+C twice:** the script stops at once and ends the programs it started. Ctrl+Break, or closing the window, stops everything at once too.

What a stop leaves is safe: a source is deleted only after its own output passed its checks, and an output takes its final name only when it is complete. A file in progress leaves at most a temporary file (the next run removes it) or a leftover in the staging folder (`--clean-staging` removes those). A recompression in place stopped during a swap leaves a second name, `<name>.<id>.jxlphoto-swap`, which the next run removes or names.

To go on, run the same command again: the sync converts what is missing, and `--delete-skipped` deletes the sources whose outputs were already written ([finishing an interrupted archive](#finishing-an-interrupted-archive)). Ctrl+C in the wizard: [the review screen](README_jxl_tools.md#the-review-screen).

## What the checks cost

- **A run that does not delete pays almost nothing** for them.
- **TIFF → JXL with a delete:** the pixel check of each page adds about a fifth to the run.
- **JXL → JXL:** in place, 27 to 45 % more; to another folder with a delete, about 65 % more (measured on 10 masters of mostly 45 MP).
- **JPEG → JXL lossless:** the reconstruction of each JPEG more than doubles the time of a transcode (about 0.3 s per JPEG).
- **The metadata check** runs on every output, deleting or not: 0.04 to 0.12 s per file with ExifTool kept open; a JXL whose profile lives only in its codestream (made from a camera JPEG with its own profile) adds one decode of that file to read the profile back.

These checks are the only thing between a damaged output and the loss of its original, so they cannot be turned off from the settings file. What is worth changing for speed instead (effort, workers, the staging folder), and what each check costs, measured: [speed and checks](speed_and_checks.md#checks-the-settings-file-cannot-turn-off).

## If a check fails

The log line says which check and why. The end of a deleting encoder run looks like this (the time and level columns left out):

```
  DELETED source | DSC_0412.tif
  DELETED source (already archived) | DSC_0413.tif
  KEEP source (pages were discarded, deleting would lose them) | scan_017.tif | re-run with --multipage-mode split to encode every page, then delete
  KEEP source (source changed since this run read it (re-exported or rewritten during the run?) — its current version was never archived) | DSC_0415.tif
  ERROR | DSC_0416.tif | round-trip verification FAILED on page 0: mean ratio 0.081, PSNR 9.7 dB — brightness is not the source's — the source is kept, its JXL was renamed DSC_0416_jxlphoto-error.jxl, and the next run encodes it again
Sources DELETED: 2 (1 already archived) | kept by a gate: 3
```

What happens next depends on the script:

- **A master that fails its pixel check (encoder).** The page is an error: its JXL is renamed `<name>_jxlphoto-error.jxl` (or `<name> (2)_jxlphoto-error.jxl` when that name is taken), the TIFF stays, and the run ends with exit code 1. The error file is kept for a look; every later run ignores it and encodes the TIFF again. Delete it once you have seen it. A master that only could not be checked (a decode that failed) keeps its name, and the TIFF stays.
- **An existing output that fails (`--delete-skipped`).** The source stays, with a `KEEP` line. For a master, the line adds when it may be one archived at another distance.
- **Any other gate.** `KEEP (...)` or `KEPT ... | ...` with the reason; the source stays, the output stays, and the summary counts it (`kept by a gate`). It is not an error.
- **A check that keeps failing** on a file that looks right: decode the output and compare it yourself ([check a round trip yourself](guide_archive_tiffs.md#check-a-round-trip-yourself)), and read [a file was kept](messages.md#a-file-was-kept). If the output is really damaged, run that file again with `--overwrite`.

A `--verify-roundtrip` run that does not delete checks each page as it is written: a page that fails is an error and gets no JXL at all.

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

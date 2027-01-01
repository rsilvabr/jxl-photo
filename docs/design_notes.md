# Design notes: why it works this way

← [JXL Photo](../README.md) · [All pages](README.md)

*A technical page, for looking something up. You don't need it to use JXL Photo: [the guide to the window](window.md) is enough.*

## Who this page is for

This page is for the reader who wants the reason behind a rule: why the encoder never resizes, why the original colour profile is kept twice, why a setting that deletes files cannot be changed from the settings file. Each section takes one decision and says the same three things: the problem, what was chosen, and what it costs.

You do not need any of it to use jxl-photo. The task guides and the script pages say what the programs do; this page says why. Where a number appears, it carries the date and the libjxl version it was measured with, and it has not been measured again for this page.

- [The encoder writes masters only](#the-encoder-writes-masters-only)
- [The original ICC travels in the XMP](#the-original-icc-travels-in-the-xmp)
- [The D50 patch](#the-d50-patch)
- [Scanner profiles and the cautious ICC test](#scanner-profiles-and-the-cautious-icc-test)
- [A PNG between the TIFF and cjxl](#a-png-between-the-tiff-and-cjxl)
- [Box order](#box-order)
- [A damaged input is an error](#a-damaged-input-is-an-error)
- [A master follows its TIFF, not the settings](#a-master-follows-its-tiff-not-the-settings)
- [Copies are made from the master](#copies-are-made-from-the-master)
- [Provenance](#provenance)
- [What a conversion leaves out is said, and keeps the source](#what-a-conversion-leaves-out-is-said-and-keeps-the-source)
- [Each output is read back](#each-output-is-read-back)
- [The round-trip floor goes by distance](#the-round-trip-floor-goes-by-distance)
- [The EXIF is written as stored](#the-exif-is-written-as-stored)
- [The decoded TIFF's tags are written as stored](#the-decoded-tiffs-tags-are-written-as-stored)
- [Safety settings stay out of the settings file](#safety-settings-stay-out-of-the-settings-file)
- [Paths](#paths)
- [How it is tested](#how-it-is-tested)

For how JPEG XL itself stores colour (XYB, native primaries, ICC blobs), see [jxl_color_internals.md](jxl_color_internals.md). For what a viewer shows and why, see [messages.md](messages.md#viewers).

## The encoder writes masters only

**The problem.** A photographer wants three things from one TIFF: an archive that can be turned back into that TIFF, a lighter copy in sRGB for the web, and a resized JPEG for a phone. If the encoder offered colour conversion, resizing and sharpening, a setting left on by mistake would turn the archive into a smaller, sharpened file that still looks like a master. Once the TIFF is deleted, that mistake cannot be undone.

**What was chosen.** The encoder has no colour conversion, no resize and no sharpening, and will not get them. It writes the master: the same pixels as the TIFF (up to the distance), the same profile, the same metadata. Every master carries `jxlphoto-src` and `jxlphoto-srcsum`, the proof that "this JXL is this TIFF" on which `--delete-source` relies ([Provenance](#provenance)), and the decoder can only give the TIFF back from a file that is the TIFF. The lighter copies are made from the master by two other scripts, and they never carry that proof:

| You want | Script |
|---|---|
| A lighter JXL in another colour space or size | `jxl_recompressor.py` |
| A JPEG or PNG to share or print | `jxl_jpeg_transcoder.py` |
| A TIFF in another colour space | `jxl_tiff_decoder.py --matrix --target-icc` |

**What it costs.** One extra step: a copy is a second command (or a second row in a list of folders), run after the master exists. In return, no option of the encoder can change what a master is. The wizard and the presets run both steps for you; see [guide_copies.md](guide_copies.md).

## The original ICC travels in the XMP

**The problem.** A TIFF exported from Capture One carries a 940-byte ProPhoto profile with Kodak's tone curves and copyright. A lossy `cjxl` encode does not keep that profile: it reads the primaries and the white point and, when the curve is a standard one, stores only those ("native primaries"). On the way back, `djxl` builds a generic profile from the primaries. The colours display the same, but the profile has lost its curves, its copyright and its calibration details, and a calibrated workflow wants the original.

```
Plain cjxl/djxl, lossy:    TIFF (ProPhoto, Kodak TRC) -> JXL (native primaries)  -> TIFF with a generic profile
Plain cjxl/djxl, lossless: TIFF (ProPhoto, Kodak TRC) -> JXL (the ICC itself)    -> TIFF with the ORIGINAL profile
With this toolkit, both:   TIFF (ProPhoto, Kodak TRC) -> JXL (+ the ICC in XMP)  -> TIFF with the ORIGINAL profile
```

A lossless JXL does keep the whole profile in its codestream, and a plain `djxl` gives it back byte for byte (measured with libjxl 0.13.0 on Capture One ProPhoto and SilverFast profiles, 2026-11-27). A lossy one keeps only the primaries and a standard curve; for a profile with a table curve it keeps the whole profile but returns the pixels in linear sRGB ([measured 2026-09-25](jxl_color_internals.md#lossy-jxl-with-an-icc-blob-what-djxl-returns-measured-2026-09-25)).

**What was chosen.** The encoder reads the profile from the TIFF byte for byte and stores it, base64-encoded, as a `jxlphoto-iccprofile:<base64>` item in the XMP `dc:Relation` of the JXL (`EMBED_ICC_IN_JXL`). The decoder's Roundtrip mode attaches that profile to the decoded pixels, so the TIFF comes back with the original. Putting it in the XMP, and not trying to coax `cjxl` into keeping it, means the same route works for lossy and lossless, for every profile, and does not depend on what a given `cjxl` does with a profile. Files written by v2.18.x or older kept it in the XMP `CreatorTool` as `ICC:<base64>`; those are still read, and a new encode moves the copy to the token ([metadata_written.md](metadata_written.md#the-icc-copy-jxlphoto-iccprofile)).

**What it costs.** The JXL grows by the size of the profile in base64 (a third more than the profile itself: about 1.3 KB for a camera profile, a few hundred KB for a large scanner profile). A program that does not know the token ignores it: an older version (before v2.19.0) decoding a newer file gets the right pixel numbers and no ICC tag, which a viewer then shows as sRGB (measured 2026-11-02). That is why the setting is a safety setting: switching it off makes lossy files decode with a generic profile.

## The D50 patch

**The problem.** Every ICC profile has a 128-byte header, and bytes 68 to 79 hold the illuminant of the profile connection space. The ICC specification requires D50 there for every profile, including sRGB and Adobe RGB (whose own white point is D65), so that colour-management software has a fixed reference to convert between profiles. The exact bytes are `0000f6d6 00010000 0000d32d`. Kodak's `ProPhoto.icm`, the ProPhoto RGB profile that Windows ships and that Capture One embeds in a ProPhoto export, stores the last value 2/65536 off (`d32b`). Photoshop, IrfanView and browsers ignore it. `cjxl` and ExifTool validate profiles strictly, and when this was first found the error read `Invalid ICC profile (bad connection space)`, with the JXL then reporting an uncalibrated colour space.

**What was chosen.** For a long time the encoder rewrote those 12 bytes to the exact value in the copy handed to `cjxl` when the profile was a near miss (each of X, Y and Z within 4/65536 of the specification). It no longer does by default: `D50_PATCH_MODE = "off"`. Measured in 2026-12, the patch never changed a pixel. No colour engine tested reads that header field in a conversion (littleCMS on every 8-bit colour, ImageMagick at 16 bits, libjxl 0.11 to 0.13), libjxl accepts a deviation up to 0.01 there (the near miss is under 4/65536), and the lossy codestream came out byte for byte the same with and without it. Left as it is, the only trace is a libpng warning inside `cjxl` (`PCS illuminant is not D50`), and a lossless master keeps the TIFF's profile byte for byte in its codestream as well. The copy stored in the XMP was always the original, unpatched, in every mode.

**What it costs.** Nothing, either way. `--d50-patch auto` (only a near miss) and `on` (every profile) remain for a reader that demands the exact D50; in a v4 profile with a Profile ID the patch makes that ID invalid. Masters written with the patch need nothing done. A profile whose header illuminant is far from D50 (beyond libjxl's tolerance) is a different case: `cjxl` refuses it in a lossless encode, and the encoder then encodes the page without it, the profile in the XMP only ([what the encoder does with the profile](README_jxl_tiff_encoder.md#what-the-encoder-does-with-the-profile)). The setting and its summary line: [README_jxl_tiff_encoder.md](README_jxl_tiff_encoder.md#d50-illuminant-patch).

## Scanner profiles and the cautious ICC test

**The problem.** A film scanner's profile (SilverFast `SFprofT` on an Epson, VueScan's) is an input-device profile with a large lookup table (an `A2B0` of about 217 KB in the case that was measured). In a lossy encode `cjxl` has to convert the pixels to its internal XYB space, and to do that it reads them through the profile. With such a profile the pixel range collapsed: the maximum of a 16-bit scan went from 24,974 to 4,889, about a fifth, and the decoded image was almost black. The lossless path, which stores the pixels and the profile as they are, was correct. The same came out with libjxl 0.11.2 and 0.12.0; changing the curves in the profile did not help, which points at the table; LittleCMS (Pillow) reads the same profile without the darkening, so the profile is not broken, it is how `cjxl` applies it. `djxl` does not darken a file encoded without the profile, so the damage happens in the encode. (Found while building the first version, before v1.0; the early notes do not give a clean mean-value table, so none is repeated here.)

**What was chosen.** For a lossy encode, the encoder may leave the profile out of the `iCCP` chunk of the intermediate PNG. `cjxl` then codes the pixels as plain RGB and does not apply the table; the original profile is still stored in the XMP, so the decoder restores it. Whether to leave it out is the setting `ICC_PNG_STRATEGY`, and the default is `cautious`:

- Each profile not seen before is test-encoded once, at 64 by 64 pixels, in 8 and in 16 bits, and decoded. If the result is not the input, the profile is skipped.
- The verdict is cached per profile, per distance, per `cjxl` version and per test generation (a change in how the test judges, such as testing a grey profile on a grey image, retests every profile once).
- A test that cannot run (`cjxl` killed, a timeout, a `cjxl` that fails on the same image without the profile too, as a full temp disk does) gives no verdict: that file keeps its profile in the XMP only, and nothing is cached.
- A lossy file whose profile would come back as an ICC blob is never embedded, whatever the brightness ratio of the test says.

The simpler strategies (`heuristic`: skip above 50 KB or for a `scnr` profile; `always`; `skip`) are in [the encoder page](README_jxl_tiff_encoder.md#scanner-profiles-and-lossy-encodes).

**What it costs.** A short test the first time a profile appears, then a lookup. And a limit that is not hidden: a JXL made with the profile left out is tagged sRGB, so some viewers show shifted colours until it is decoded to a TIFF. For scans, the JXL is the archive and the decoded TIFF is the image. The decoder can also read the older kind of file, where such a profile was embedded as a blob: it detects that from `djxl`'s two profile outputs, decodes to float and converts to the original profile with ImageMagick, and keeps the JXL (never deletes it) when the profile has no way back ([the decoder page](README_jxl_tiff_decoder.md#a-lossy-icc-blob-of-a-scanner-profile-is-decoded-but-never-deleted)). Why a float decode, in plain words: [jxl_color_internals.md](jxl_color_internals.md#why-the-fix-goes-through-a-float-decode-the-plain-version).

## A PNG between the TIFF and cjxl

**The problem.** `cjxl` does not read TIFF; given one it answers `Getting pixel data failed`, which does not say why. The obvious detour, ImageMagick, was worse: with Capture One TIFFs it produced a valid-looking file that had silently become 8-bit sRGB. The cause traced then was malformed EXIF tags (`PixelXDimension` and `GainControl` stored as 2-byte SHORT where the standard says 4-byte LONG): ImageMagick tried to recover, lost the profile and the bit depth, and warned about nothing.

**What was chosen.** `tifffile` reads the TIFF (it tolerates such tags), and the toolkit writes the pixels to a 16-bit PNG itself, in pure Python, with no image library that could alter them, and pipes it to `cjxl` on its standard input. With `USE_RAM_FOR_PNG = True` (the default) the PNG never touches the disk. The PNG's compression is zlib level 0: 16-bit photographic data barely compresses, and level 0 took the Python time per 43 MP file from 6.55 s to 0.40 s (measured on a 43 MP file).

**What it costs.** The PNG for one page is held in memory while `cjxl` reads it, which is part of the "RAM per worker" figure ([README_jxl_tiff_encoder.md](README_jxl_tiff_encoder.md#ram-per-worker)). A PNG written by hand has to be exactly right, so the encoder's round-trip check (decode the JXL and compare it with the TIFF's pixels) is the proof that nothing changed on the way.

## Box order

**The problem.** A JXL file is a container of named boxes, like a zip of sections. The metadata can sit before or after the image data (`jxlc`, or several `jxlp` boxes in a lossy file). IrfanView looks for the EXIF in the first 1,024 bytes of the file and nowhere else (asked of version 4.76): a plain `Exif` box, offset 0, that begins at byte 1,008 at the latest. After ExifTool injected the EXIF, the box order was `ftyp`, `jxll`, `jxlc`, `Exif`, `xml `: the EXIF was in the file and confirmed with `exiftool -v3`, and IrfanView showed no metadata at all. Lightroom's own files put `Exif` and `xml ` before the codestream. A second trap sat in the first fix: a lossy file has many `jxlp` boxes, and a reorder that keyed boxes by name in a dictionary collapsed them into one and silently cut the image. And cjxl's default for the EXIF and XMP it copies from a JPEG is a Brotli-compressed `brob` box, which IrfanView cannot read.

**What was chosen.** One rule, written once (`_ordered_box_parts` in the common module) and used by every script that writes boxes. The order:

1. the structure boxes (`JXL `, `ftyp`, `jxll`);
2. the metadata, with the `Exif` box before the XMP (`jbrd` and `brob` go here too);
3. any other box that stood before the codestream (the Explorer thumbnail);
4. the codestream boxes, in their original order (the lists keep every `jxlp`);
5. the rest.

Lossy output is made with `--container=1`, so there is a container for ExifTool to write into; lossless output already has one, and forcing it there changes how the profile is stored. The transcoder asks `cjxl` for plain metadata boxes, never `brob` unless `--compress-metadata` is given. The encoder assembles the finished master in one pass with this rule, and the maintenance modes that rewrite existing files (the Explorer thumbnail refresh, `--repair-jbrd`) put the `Exif` first too; the refresh leaves every other box of a file, which may be another program's, in the order it had.

**What it costs.** One more rule that every path writing boxes must keep. A JPEG's lossless archive (a `jbrd` container) is the exception to rewriting: it is never edited, because its boxes must rebuild the JPEG byte for byte. What each viewer shows is in [messages.md](messages.md#viewers).

## A damaged input is an error

**The problem.** The libraries under the toolkit repair what they read. tifffile fills a strip that is cut short, empty or past the end of the file with zeros and says so only in its own log; cjxl turns the missing part of a cut JPEG into grey, and a PNG whose checksum fails into a picture, both with exit code 0. The check that followed then compared the JXL with the same padded read, so it passed, and `--delete-source` removed the only complete copy.

**What was chosen.** The input is checked by a reader that is not the tool on the path, before anything is written. A TIFF's strips and its chain of pages by a reader on the standard library (the Deflate strips are inflated); a PNG whole (every chunk's CRC-32, the zlib stream to its Adler-32, the bytes IHDR asks for); a JPEG by cjxl's strict parser and, with ImageMagick, libjpeg's read. Damage is an `ERROR` for that file, whatever the settings: nothing is written and the source stays. The decoder reads the TIFF it wrote back the same way and compares a sum of the pixels taken before the write. And before a JPEG or PNG is deleted for its JXL, the JXL is decoded and compared with it: pixel-identical when lossless, the floor of [the round-trip floor](#the-round-trip-floor-goes-by-distance) otherwise.

**What it costs.** Time on every file: about 0.3 s for a TIFF with its strips inflated (the 160 real TIFFs of the battery), about 0.03 s per megapixel for a JPEG's check before the encode and 0.045 s per megapixel for the comparison before a delete (8 real JPEGs of 7 to 45 MP, 2026-12-07); what each one costs and risks is in [speed_and_checks.md](speed_and_checks.md#checks-the-settings-file-cannot-turn-off). And a limit that is not hidden: a bit flipped inside image data that every decoder accepts cannot be found in a JPEG.

## A master follows its TIFF, not the settings

**The problem.** After a library has been archived, a distance or an effort in a preset is changed, or tried once and saved by accident (`d=3`). If a re-run reacted to that, one wrong value would quietly re-encode every master, a rebuild that takes hours on a large library, and once the TIFFs are gone there is no way back.

**What was chosen.**

- The encoder's sync compares dates: a master is encoded again when its TIFF is newer. A new distance or effort applies to new TIFFs, and to existing ones only with `--overwrite`, which is a deliberate rebuild.
- One content check sits beside the date. A TIFF newer than its master but with exactly the bytes the master was made from (a backup restored with a new date) is a skip: the master records a digest of its TIFF, and the run compares. Where the digest cannot be read, the date alone decides. The master's own date is never moved to make a run skip, because the copies compare their dates with the master's.
- Copies behave the other way on purpose: a copy follows its master and its recipe (`jxlphoto-derived:<recipe>`), so a newer master or a changed recipe makes it again.

The table of what a re-run redoes: [behavior_and_limitations.md](behavior_and_limitations.md#what-a-re-run-redoes).

**What it costs.** Changing the quality of a library you already archived is explicit work: one `--overwrite` run. Reading every master's encode record on every sync would also have slowed every run for a question the date answers.

## Copies are made from the master

**The problem.** A lighter copy (sRGB, 2048 px) could come from the TIFF or from the master. A path from the TIFF would add a second way of producing output pixels to the encoder, whose outputs the delete gates trust.

**What was chosen.** Copies come from the master JXL. The extra generation costs almost nothing: on a 16 MP ProPhoto export, a master at `d=0.05` converted to sRGB at `d=1.0` measured 38.086 dB against 38.102 dB for a direct encode of the TIFF at the same size, a difference of 0.017 dB. So the two routes tie, and the master route needs no code path from the TIFF to a derivative.

**What it costs.** The master has to exist first. A copy is a derivative: it records its recipe in `jxlphoto-derived`, drops `jxlphoto-src` and `jxlphoto-srcsum` (so it can never prove that a TIFF is archived), is never made in place, never deletes anything, and refuses to overwrite a file that is not one of its own derivatives, even with `--overwrite`. The rules in full: [README_jxl_recompressor.md](README_jxl_recompressor.md#derivatives-colour-conversion-resize-and-sharpening). What a copy never replaces: [guide_copies.md](guide_copies.md#a-copy-never-replaces-a-master).

## Provenance

**The problem.** `--delete-source` must be able to say "this TIFF is safely archived", and a file name proves nothing: `photo.jxl` can be another photo's, a copy, an older version or the user's edit.

**What was chosen.**

- Every output records what it came from, in `dc:Relation` of its XMP (the full list: [metadata_written.md](metadata_written.md#markers-in-xmp-dcrelation)).
- A master carries `jxlphoto-src` (the source) and `jxlphoto-srcsum` (a short digest of the source's content), plus the page, page count and group for multi-page TIFFs. The delete gates read them: only a file whose marker names this source, and whose content then checks out, counts.
- Every JXL encoded from pixels (a master, a re-encode, a copy; never a JPEG's lossless archive) also carries `jxlphoto-codesum`, the first 32 hex digits of the SHA-256 of its own codestream. A lossless JXL has no checksum of its own, and djxl decodes most files with a flipped bit with exit code 0 (77 of 80 single flips in a lossless master at effort 1, measured). So before a master is decoded, replaced in place or relied on by a delete, its codestream is hashed and compared with the record: a mismatch is an error for a source and a KEEP for an output. A file with no record (written before v2.31.1, `--strip`, another program's) is used as before. Metadata edits and the order of the boxes do not change the record, and a copy never inherits the master's.
- A master that holds a TIFF page's private tags or Photoshop block over 4 KB in its tag box (a `uuid` box, [the encoder page](README_jxl_tiff_encoder.md)) names it with `jxlphoto-tagbox:<SHA-256 of the box's records>`. A box without its mark, a mark without its box, or records other than the mark names keep the file at every gate that decodes, replaces, recompresses or deletes: `exiftool -all=` removes the box and the mark together, and nothing then says the JXL ever held those tags.
- The decoder's TIFFs carry their own marker and a digest of their pixels, so an original TIFF is never overwritten by a decode, and an edited decode is not decoded over without `--overwrite`.
- Copies never carry the master's proof.
- A JPEG's lossless archive carries no markers at all: any extra XMP box in a `jbrd` container breaks `djxl --reconstruct_jpeg`. For those the proof is the MD5 line in `checksums.md5` and a real reconstruction before the JPEG is deleted.

**What it costs.** A file with no marker (made by another program, or by an old version) cannot vouch for anything: the delete gates keep the source. A marker that cannot be read is "cannot tell", never "no marker", and the gates fail closed on it. What each conversion proves before it deletes: [guide_delete_safely.md](guide_delete_safely.md#what-each-conversion-proves-before-it-deletes).

## What a conversion leaves out is said, and keeps the source

**The problem.** A conversion that carries a list of things loses everything not on the list: a JPEG's comment, a phone's own APP segments, a PNG's `pHYs` and text chunks, a TIFF's private tag of 200 KB or its Photoshop paths have no place in the JXL, and a delete after the conversion dropped them without a word.

**What was chosen.** The list is of what a re-encode carries, one table per format (`_JPEG_SEGMENT_POLICY`, `_IRB_POLICY`, `_PNG_CHUNK_POLICY`, `_PNG_TEXT_POLICY`); anything not in it is left out, named per file (`Not carried | <file> | ...`), and the source is kept at the delete gates, with or without `--delete-source`. Some of it has a place now. A PNG's small chunks (up to 4 KB) and its colour chunks ride as `jxlphoto-pngchunk` tokens, and a faithful PNG export puts them back and takes out the colour chunks djxl would invent. A TIFF page's private tags and Photoshop block over 4 KB ride in the master's tag box (a `uuid` box, up to 64 MB each), the decoder writes them back byte for byte, and the delete gates compare the box with the TIFF first. Photoshop layers (37724) stay out. The lossless JPEG archive keeps every byte and deletes as before.

**What it costs.** A lossy JPEG with a comment keeps its original, and a TIFF with layers keeps its TIFF: the toolkit says why and leaves the decision to you. That is the point of the rule.

## Each output is read back

**The problem.** A conversion writes metadata with ExifTool and cjxl, and a write counted as done when the program's exit code said so. ExifTool rewrites the values it copies (a fraction reduced, a string's trailing spaces cut, a LONG written as SHORT), adds the tags the EXIF standard calls mandatory and leaves out the ones it does not know -- none of it changes the exit code. A cross-review found a dozen such differences, each on a route no test looked at.

**What was chosen.** One function (`_metadata_diff`, in the common module) compares an output with its source after a conversion, by reading both files, never the command that wrote them:

- the EXIF directories as stored, tag by tag (type, count and bytes) in both directions, so a tag added shows as well as a tag lost;
- the XMP, IPTC, Photoshop and maker-note fields, in one ExifTool reading of both files, every value as text; the XMP is also read as the file stores it, so a value ExifTool converts on reading (`10/2500` and `1/250` are the same number to it) is still compared as written;
- a maker note's bytes: when they differ, that is a difference of its own, next to what ExifTool reads of it (ExifTool shows neither an unknown tag nor what a binary value holds). ExifTool moves a maker note's data and corrects its offsets whenever it rewrites a file, so a good copy can differ there too;
- the TIFF tags the toolkit carries as tokens, the ICC profile byte for byte (a profile that lives only in a JXL's codestream: its colour encoding, or the ICC blob itself, read back with `djxl --orig_icc_out` and compared byte for byte; "cannot compare" only when that decode fails), the page count, the toolkit's structure tokens (bit depth, grey, SubfileType, extra samples, page index and count) against the TIFF page they describe or from one JXL to the next, and the JPEG segments and PNG chunks a lossy conversion leaves out.

A file one of the readers cannot read, an XMP packet ExifTool cannot parse among them, is a difference of its own ("unread"), never "the same". What the toolkit writes itself (its markers, its History entry, the encode record) and what a route is meant to change (the orientation of an upright copy, the sizes of a resized one) are listed in one place each, per route; a route the list does not name is itself an "unread" difference. Every group it compares has a test that changes only that group and wants a difference: a comparator that quietly stops looking at one group is the failure this guards against.

Each difference gets one of three verdicts. What a route changes on purpose is declared and says nothing. What a route cannot carry (a JPEG's comment segment, a TIFF tag over the tag box's limit, an XMP ExifTool had to copy by name, a maker note ExifTool cannot read, the pages `--multipage-mode ignore` leaves out) is reported: one `Metadata left out` warning per file, and the source is kept at every delete gate and at the recompressor's in-place swap. Anything else, and a check that cannot run, is the file's error: the output does not take its final name, and the text never says "round-trip verification" (photo-backup reads that phrase). An output an earlier run wrote (`--delete-skipped`, an adoption) is judged the same way but only ever keeps its source. The summary counts the first two kinds: `Metadata: N file(s) with something left out, M with an unexpected difference`, and `metadata_left_out` / `metadata_unexpected` in `##JXLSUM##` and `--summary-json`. Why an error and not a warning: a master that does not match its source is worse than a conversion that fails, and a failure is seen. No file of the owner's real fixtures gives an unexpected difference (measured over every route in round 124); a new one is a bug in the writer or the reader, never an entry in the "declared" list.

Not compared yet: the EXIF thumbnail directory (IFD1), a TIFF's SubIFDs and a JXL's other boxes; of two XMP packets in one JPEG, the first only (as ExifTool reads it); the structure tokens of a scan (`jxlphoto-scan`) and of a thumbnail page (`jxlphoto-thumb`) against the TIFF, which are the encoder's judgement of a page, not its tags. Some conversions run no check at all: the lossless JPEG archive (its JPEG comes back bit for bit, checked otherwise), an encode with `--strip`, the decoder's `none` mode, and a file whose metadata copy already failed.

**What it costs.** One more ExifTool reading per output (0.04-0.12 s with ExifTool kept open, measured 2026-12-08), and one decode of a JXL whose profile lives only in its codestream. And a refusal where before there was a number: since v2.31.1 every route is enforced, so an output that leaves something out keeps its source, and an unexpected difference is the file's error.

## The round-trip floor goes by distance

**The problem.** Before a TIFF is deleted for its lossy master, the master is decoded and compared with it: a mean ratio and a PSNR floor. The floor was 20 dB at every distance, a margin a `d=0.05` master never comes near: a wrong picture of decent quality passed.

**What was chosen.** For the encoder and the recompressor the floor goes with the distance: 32 dB up to `d=0.1`, 25 up to 0.25, 22 up to 0.5, 20 above (`_LOSSY_PSNR_FLOORS`; never below `VERIFY_LOSSY_MIN_PSNR`). Measured on 107 pages of real TIFFs with the encoder of v2.31.1-dev22 (2026-12-09), the lowest PSNR is 39.9 dB at `d=0.1`, 32.8 at 0.25, 29.4 at 0.5 and 27.9 at 1.0, always a grainy 8-bit film scan; the owner chose the table with more room than the measure needs. The transcoder, which compares a JPEG or PNG with its lossy JXL, uses 25 dB, and 18 above distance 1 (grainy 8-bit scans reach 23.8 dB at distance 10, another picture 5 to 15): of 71 real JPEGs the lowest, a ProPhoto one, stays at about 31.4-32.2 dB at every distance (the limit of its colour conversion), the next at 36.9 dB at `d=1.0`. Below the floor is the file's error and the source stays.

**The worst part.** An average hides a small wrong part: a grey 1 % of a photo leaves 45 dB of the whole. Since v2.31.3 the worst 64 x 64 pixels are asked too: 23 dB up to `d=0.1`, 21 up to 0.25 (`_LOSSY_TILE_FLOORS`). Measured on 138 real pages the lowest is 34.2 dB at 0.1 and 29.8 at 0.25, and planted damage gives 0 to 19.3. Above 0.25 there is no such floor: an honest region full of pixel-sized colour detail (a screen, a halftone) falls to 18-22 dB there, and no number tells it from damage.

**What it costs.** A safety setting that is a table, and a number to revisit if a codec changes. The settings are listed in [settings.md](settings.md#safety-settings).

## The EXIF is written as stored

**The problem.** ExifTool, copying EXIF by tag, rewrites values (`10/2500` comes back as `1/250`, a string's trailing spaces are cut, a LONG is written as a SHORT), adds the tags the standard calls mandatory (`ColorSpace`, `ExifVersion`, `YCbCrPositioning`...), rebuilds a maker note, and leaves out the tags it does not know, all with exit code 0. On a master that is the only copy, that is a change of the metadata.

**What was chosen.** The EXIF block is not copied by tag. The encoder builds it in Python from the TIFF page's own directories and writes it whole (`-api NoMandatory=1 -Exif<=`); the maker note goes in a second command, because the two do not combine in one, copied by ExifTool or, when ExifTool cannot parse or rebuild it faithfully, put back as stored with a warning. A note whose format holds no offset (SilverFast's, a text) is in the block from the start: ExifTool chooses how to read a note by the camera's name before it looks at the note, and takes SilverFast's for a Canon's or a Nikon's directory in a scan that names one. The recompressor and the transcoder write the source's block as stored too (a JXL's Exif box, a JPEG's APP1, a PNG's `eXIf`) after the copy cjxl made is taken out, and the transcoder writes the XMP as one block (a JPEG's Extended XMP merged into one packet first). The EXIF writes come last. A run's own edits (the orientation of an upright copy, the sizes of a resized one, `--encode-tag software`) are made inside the block, in Python, in bytes the block does not reference. A later page of a multi-page TIFF without an ExifIFD of its own gets page 0's, marked `jxlphoto-exif:inherited`. ExifTool 12.71 or later is needed for `NoMandatory`; an older one warns once and the check reports the tags it adds.

**What it costs.** More code of our own on the metadata path, which is why every output is read back ([above](#each-output-is-read-back)). A block that would not fit a JPEG's APP1 once edited, or one the reader cannot read, goes the old way (by tag) with a line in the log, and the output is checked all the same.

## The decoded TIFF's tags are written as stored

**The problem.** The decoder wrote a TIFF with tifffile and then its EXIF with ExifTool. tifffile writes a resolution of 1/1 pixel when it is given none and refuses the tags it writes itself; ExifTool, as above, rewrites values and adds tags. So a TIFF that came back from its JXL differed from the original in small ways, and the pages after the first got only a fixed short list of tags (an earlier choice, to keep the code simple). The decoded TIFF is what lets a run delete the JXL: it should be the original's tags.

**What was chosen.** Each page gets the EXIF block its JXL holds, as stored, written into the TIFF in Python right after tifffile has written the pixels and before ExifTool runs: the page's directory is written again at the end of the file with every tag of the block (the tags tifffile added and the block does not have are taken out), the EXIF, GPS and Interop directories after it, and the pointer that led to the old directory is changed last. The file is then read back, every page and every value compared, and any difference puts the file back as it was (the patch is an error of the file, never a TIFF half written). ExifTool still copies page 0's maker note, which it knows how to move, and writes the XMP and IPTC. A note that holds no offset goes in after it, by the same append, change one pointer and read back: with such a note inside, under the name of a camera, ExifTool refuses to write the TIFF at all, so nothing of its may follow. Only a classic TIFF (not BigTIFF) is patched, and only up to 4 GB. A JXL whose block cannot be read is copied tag by tag as before, with a warning. A private tag or a Photoshop block over 4 KB that the master holds in its tag box is written back byte for byte, from the box.

**What it costs.** The old directory of each page stays in the file, unused (a few hundred bytes). A later page's maker note whose offsets cannot be proven to follow it is left out, and the JXL kept.

## Safety settings stay out of the settings file

**The problem.** Every script's settings can be changed in a JSON file that the wizard edits (the overlay). That is convenient, and it is a risk: a file left in a user folder is read by every later run of every script, from any program that starts them. A deletion switched on, a confirmation switched off or a check relaxed there would apply to a run nobody looked at.

**What was chosen.** Twenty-four names are never taken from the file, the same in all four scripts: the deletion settings and their confirmation, the guards on existing outputs, the verification thresholds, what is written or repaired (`STRIP_METADATA`, `EMBED_ICC_IN_JXL`, `AUTO_REPAIR_JBRD`) and the recompressor's policies against a lossy re-encode. If the file names one anyway, the script ignores it and logs a warning. These are chosen per run, with a flag, or by a deliberate edit of the script. The same reasoning keeps marker constants and values computed at import out of the file. The list, with each name's meaning: [settings.md](settings.md#safety-settings).

**What it costs.** A safety setting without a flag (such as `VERIFY_ROUNDTRIP`) is changed only by editing the script. That is intended. What the checks cost, which ones can be turned off and the risk of each: [speed_and_checks.md](speed_and_checks.md#checks-the-settings-file-cannot-turn-off).

## Paths

**The problem.** A real library has names such as `D:\Photos\2025 spring [FINAL]\京都\photo (2).tif`: Japanese, brackets, spaces, parentheses, a `%`, depth, another drive than the temp folder. Each tool the scripts start reads such a name in its own way, and each way failed at least once:

- **ExifTool treats `[` and `]` as wildcards**, so a folder named `[FINAL]` gave "Wildcards don't work in the directory specification" and "No matching files". It also reads its command line in the ANSI code page, so Japanese arrived mangled, and it expands `%` in a name given to `-tagsFromFile` or `<=` (`5%.tif`: a warning, exit code 0, no metadata copied).
- **ImageMagick globs `[ ]`** and formats the name it writes like `printf` (`100%off` became `1000ff`).
- **`cjxl` and `djxl` cannot open a path of 260 characters or more** on Windows without the `\\?\` prefix, which the scripts never give ImageMagick (`?` can be a wildcard there), so they keep its paths short.
- **Windows is case-insensitive**: searching for both `*.tif` and `*.TIF` finds every file twice. A folder of 90 TIFFs once looked like 180, and each was converted twice, with no error.
- **A folder name ending in a space or a dot** is cut by Windows, and its files are not seen.

**What was chosen.**

- Every ExifTool call goes through an argument file read with `-@`, where wildcard processing is off, with the character set stated as UTF-8. An argument file whose own path the code page cannot hold goes to ExifTool on standard input.
- A source whose path has a `%` is first dumped into a temporary container file, and ExifTool copies from that, because it does not expand the source operand there.
- Every path ImageMagick writes goes through one function that escapes it; its inputs are given as they are.
- Paths of 260 characters or more get the `\\?\` prefix, for `cjxl` and `djxl` only.
- File discovery filters by extension in one pass and removes duplicates by resolved path.
- A temp folder with a `%` in it, or a `TMP` of 261 characters or more, is refused at the start of a run, before any file is touched, with the reason on stderr (the second makes Windows hang inside the call that returns the temp folder).
- A folder ending in a space or a dot gets one warning per run.

**What it costs.** An extra hop (a small file, a copy) for the paths that need it, and a rule for every new tool call: a path goes through the helper, never straight onto a command line. The checks are in [How it is tested](#how-it-is-tested).

## How it is tested

The test suite (`pytest tests/`, parallel with `-n 16`) is mostly synthetic files and fake tools; it also holds real-codec tests that run `cjxl`, `djxl` and ExifTool and skip when one is missing. They exist because the mocked tests alone missed the bugs that matter: bugs in what ExifTool or a codec actually writes (a profile, a bit depth, a multi-page file, a channel count) only show on real files.

Three habits come from earlier bugs:

- **Every path test is hostile.** A test that touches a path uses a fixture folder with Japanese characters, brackets and a space (and, where it applies, a `%`), on another drive than the temp folder. A plain ASCII folder proves nothing.
- **A bug fix is proven to fail before it passes.** The new test is run against the code before the fix, and must fail there.
- **A run is repeated and fed its own output.** The second run over files the toolkit wrote itself is where the sync, the skip and the delete bugs live.

[tools/real_photo_battery.py](https://github.com/rsilvabr/jxl-photo/blob/main/tools/real_photo_battery.py) runs the four scripts end to end, as separate processes, on copies of your own photos (`py tools/real_photo_battery.py --fixtures <folder>`; the fixture layout is in the script's docstring): 16-bit exports, a film scan with an infrared channel, JPEGs, PNGs and some broken files. It checks the files on disk: delete gates, markers, exclusions, the colour profile and the pixels against an independent decode, the metadata verdict of every route (no real file may give an unexpected difference), multi-page split and rebuild, JPEG round trips, and that no run ends in a traceback. It runs inside a hostile folder, and it kills runs in the middle and runs them again. It is run before every release and after any change to what the codecs or ExifTool read or write, a delete gate or an in-place path.

Your own check of a round trip, with the commands: [guide_archive_tiffs.md](guide_archive_tiffs.md#check-a-round-trip-yourself).

← [JXL Photo](../README.md) · [All pages](README.md)

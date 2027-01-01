# What jxl-photo writes into your photos

← [JXL Photo](../README.md) · [All pages](README.md)

*A technical page, for looking something up. You don't need it to use JXL Photo: [the guide to the window](window.md) is enough.*

Everything your source file carries — the EXIF and XMP from Capture One,
Lightroom, the camera — is **copied** to the output. So is a TIFF's IPTC
block, the older keyword and caption block some programs still write: its
fields go into the XMP and the whole block rides in a marker the decoder
writes back ([IPTC copied into the XMP](#iptc-copied-into-the-xmp)). A JXL has
no IPTC box of its own, so a JPEG converted lossy gets those fields copied
into its XMP and its whole IPTC block in the same marker, and the lossless
JPEG archive keeps everything. On top of that,
the toolkit adds the few fields below, almost all of them in XMP. This page
lists every one: what it is, which script writes it, and when it is removed
again. What a JXL cannot hold at all:
[behavior_and_limitations.md](behavior_and_limitations.md#what-a-jxl-cannot-hold).

The EXIF keeps the source TIFF's byte order (little- or big-endian) in the
master, in every copy made from it and in the TIFF the decoder writes back
(files written by v2.24.x or older have a master always little-endian and a
copy always big-endian).

The master's EXIF is the TIFF page's own EXIF, **as stored**: the encoder
builds the block from the page's directories (IFD0, ExifIFD, InteropIFD,
GPS) and writes it whole, so every tag keeps its type, count and bytes, the
tags ExifTool does not know included, and nothing is added (no invented
`ColorSpace`, `ExifVersion` or `YCbCrPositioning`). Only the image's layout
tags (strips, tiles, compression, sizes) and the tags carried as
`jxlphoto-tifftag` tokens are left out of it. SilverFast's maker note and one
that is plain text hold no offset and are part of the block, byte for byte.
Any other maker note is copied by ExifTool, which moves it and corrects its
offsets; a maker note ExifTool
cannot copy cleanly goes in as the TIFF stores it, at its own place, or is
left out when it cannot sit there (log lines `Maker note as stored`, `Not
carried`). A tag the block cannot hold (a value over 1 MiB, a 64-bit or IFD
type) is said per file (`Not carried`) and a delete keeps the TIFF. A
multi-page TIFF gives each page its own EXIF; a later page with none of its
own gets page 0's and the mark `jxlphoto-exif:inherited`. Masters written by
v2.31.0 or older had the EXIF copied tag by tag by ExifTool, with a
few values rewritten and tags added or dropped
([known issues](known_issues.md)).

The recompressor carries the source JXL's EXIF block the same way, as
stored, into a re-encode, a derivative and a file replaced in place; the
only EXIF edits it makes (the orientation reset of a JXL made from a JPEG,
a derivative's sizes, `ENCODE_TAG_MODE = "software"`) are made in that
block, each value where it was and the maker note untouched.
Recompressed files written by v2.31.0 or older had the EXIF copied
tag by tag ([known issues](known_issues.md)).

The decoder does the same for the TIFF it writes: each page gets its JXL's
EXIF block as stored, nothing added and no value rewritten, a later page with
the tags of its own ([what comes back](README_jxl_tiff_decoder.md#metadata-what-comes-back)).
A block that cannot be read as stored is copied tag by tag (log line
`EXIF copied tag by tag`). TIFFs written by v2.31.0 or older had the EXIF
written tag by tag ([known issues](known_issues.md)).

The JPEG transcoder does the same on its lossy routes: a JPEG or PNG
converted to JXL with `--force-convert` gets its source's EXIF block (the
JPEG's APP1, the PNG's `eXIf`) as stored, maker notes included, and every
JPEG or PNG it exports from a JXL gets the JXL's block as stored. The only
EXIF edits of an export (the orientation, the EXIF thumbnail and the sizes
of a picture turned upright or back into its stored order, a resized copy's
sizes, the `InteropIndex` of a colour-converted one) are made in that block,
each value where it was. A block that cannot be read as stored, or that is
larger than a JPEG's EXIF segment holds (a PNG's or a TIFF's can be), is
copied tag by tag as before in a converted or resized copy (log line `EXIF
copied tag by tag`). A plain JPEG export of such a file fails; use `--to-srgb`,
a resize, or PNG. Files the
transcoder wrote with v2.31.0 or older had the EXIF copied tag by tag
([known issues](known_issues.md)).

Every script copies the XMP as **one block**, so it keeps namespaces ExifTool
can read but not write (SilverFast keeps its IR and dust-removal settings in
one; a scan decoded without it is no longer recognised as having an IR
channel) and every value as written. A JPEG whose XMP is split into Extended
XMP segments is put back together in the JXL; an XMP over 64 KB exported
into a JPEG is copied field by field, which splits it into such segments.
In the JPEG transcoder so is a packet ExifTool reads but will not edit (a
property written twice, as some older programs did; log line `XMP copied by
name`). The other scripts stop with an error for that file and keep it. Verbatim copies and the `jbrd` container
keep every byte.

Editing the metadata of such files yourself: copy the file first, on a local
disk. In a JXL made from a JPEG any edit with ExifTool rebuilds the maker note
(a preview in it can be lost), and in a lossless JPEG archive it ends the way
back to the JPEG ([never write into an archive](guide_jpeg_archive.md#in-short)).

Every output is then **read back and compared with its source**, tag by
tag (the EXIF directories as stored, ExifTool's reading of XMP, IPTC and the
maker note, the ICC profile, the TIFF tags carried as markers or in the tag
box): what the conversion changes on purpose is listed per route in the
code; what the output cannot hold (a JPEG's comment, an XMP copied field by
field) keeps its source and is said per file (`Metadata left out`); anything
else is the file's error. The messages:
[messages.md](messages.md#metadata-check-n-differences-in-the-log).

No field the toolkit writes contains a readable file name, folder, user name
or computer name. Two of them are hashes of the source's path, so they cover
whatever that path holds (`C:\Users\<name>\...` includes your user name). See
[What these fields reveal](#what-these-fields-reveal) for what a hash can and
cannot give away.

**On this page:** [At a glance](#the-fields-at-a-glance) · [Markers](#markers-in-xmp-dcrelation) · [IPTC](#iptc-copied-into-the-xmp) · [History](#processing-history-xmpmmhistory) · [Copies](#derivatives) · [Where nothing is written](#where-nothing-is-written) · [What it reveals](#what-these-fields-reveal) · [Check a file](#checking-a-file-yourself)

## The fields at a glance

| Field | What the toolkit puts there | Written by |
|---|---|---|
| `XMP-xmp:CreatorTool` | nothing — it keeps naming the program that made the photo. Files written by v2.18.x or older carry the ICC copy there, as `ICC:<base64>` after the program name (`Capture One Windows \| ICC:…`); [see below](#the-icc-copy-jxlphoto-iccprofile) | encoder and recompressor of v2.18.x or older |
| `XMP-dc:Description` | your caption, untouched — also one that starts like an encode record (`cjxl d=1 e=7 …`; v2.31.0 and older cut it). Filled from the IPTC caption when the XMP has none (a TIFF's master, and the transcoder's lossy JPEG → JXL, with the other `IPTC_TO_XMP_FILL` fields). With `ENCODE_TAG_MODE = "title"` (and in every file written by v2.23.x or older) also a copy of the encode record after it — Windows shows this field as the **Title** | encoder, recompressor (`"title"` only) |
| `XMP-exif:UserComment` | a copy of the encode record — Windows shows it as **Comments** | encoder, recompressor (`ENCODE_TAG_MODE = "comment"`) |
| `EXIF:Software` | a copy of the encode record after the program name | encoder, recompressor (`ENCODE_TAG_MODE = "software"`) |
| `XMP-dc:Relation` | `jxlphoto-*` tokens — see [the next table](#markers-in-xmp-dcrelation). Your own Relation values are kept | all four scripts |
| `XMP-xmpMM:History` | one entry per output: `Action` (`converted`, or `derived` for a derivative), `When`, `SoftwareAgent` = `jxl-photo <version> (<github link>) with libjxl <version>` (the libjxl part since v2.30.0), `Parameters` = `<script>: from <type> to <type>`, and at its end the **encode record** (encoder, recompressor and the transcoder's lossy JPEG/PNG → JXL; entries written by v2.23.x or older have none). Earlier entries (Capture One, previous runs) are kept | all four scripts |
| `ExifImageWidth/Height`, `XMP-exif:PixelX/YDimension` | corrected to the new size | derivatives that were resized |
| `ExifImageWidth/Height`, the EXIF thumbnail (IFD1) | an output whose pixels were turned upright by the JPEG's EXIF Orientation: the two sizes swapped for a quarter turn, the thumbnail (in the stored, lying order) removed | transcoder (PNG, upright JPEG), recompressor; the decoder's TIFF (sizes only) |
| The tag box (ISO BMFF `uuid` box `3ec2d701-d332-420e-97ba-9a67bdf338ce`, not a metadata field) | `jxlphoto-tifftags:v1:<sha256 of the records>` and, per tag, its code, TIFF type, byte order and bytes as stored: a TIFF page's private tags over 4 KB and its Photoshop image resources (34377) over 4 KB, up to 64 MB each. The decoder writes them back into the TIFF byte for byte; the delete gates compare it with the TIFF and with its `jxlphoto-tagbox` mark ¹³ | encoder (a TIFF page with such tags); kept by a recompressor re-encode, never by a derivative, a JPEG or a PNG |
| A thumbnail box (ISO BMFF `uuid` box, not a metadata field) | `jxlphoto-thumbnail:v1:<image data bytes>:<hash>` and a 768 px sRGB JPEG of the image, for [jxl-thumb](https://github.com/rsilvabr/jxl-thumb); the hash names the image data it was made from, so it is shown only while current ([details](README_jxl_tiff_encoder.md#explorer-thumbnails-explorer_thumbnail---explorer-thumbnail)). Reveals nothing the image does not, while it is current. A metadata edit keeps it, and it stays correct. A program that changes the pixels writes a new file without it (ImageMagick, cjxl, GIMP 3.2, darktable 5.4: measured). This matters only for privacy: a program could replace the image but copy this box, and none is known to. That file would still hold a small copy of the old version. If you edited a photo to hide something, export a new file before you share it ([known limits](behavior_and_limitations.md#known-limits-by-design)) | encoder and recompressor (`EXPLORER_THUMBNAIL = "auto"`: every output when jxl-thumb is installed, lossless outputs otherwise); the recompressor's `--refresh-explorer-thumbnails` on existing files. Never in a `jbrd` container; never copied to another file |

### The ICC copy (`jxlphoto-iccprofile`)

A lossy JXL does not always keep the exact ICC profile: some come back from
`djxl` as a generic linear-sRGB decode. The base64 copy is what lets the
decoder give a TIFF back **in the original profile, with the original curves**
(see [jxl_color_internals.md](jxl_color_internals.md)). It is usually 1–3 KB;
a scanner profile with lookup tables can be larger.

Since v2.19.0 it is a `jxlphoto-iccprofile:<base64>` token in
`XMP-dc:Relation`, with the other markers. Up to v2.18.x it was appended to
`XMP-xmp:CreatorTool` as `ICC:<base64>`, where every program that shows "the
software that made this file" printed the whole block.

- Files written up to v2.18.x keep working: the decoder, the transcoder and
  the recompressor read the token first and the old `CreatorTool` copy second.
- Nothing rewrites your existing files. An output written **from** an old file
  moves the copy (a recompressor re-encode or derivative; a re-encode of the
  TIFF with the encoder): the profile goes to the token and `CreatorTool`
  goes back to the program name.
- **An older version cannot read the token.** Decoding a v2.19.0+ file with
  v2.18.x or earlier loses the exact profile: the decoder falls back to what
  `djxl` reports, and a file whose pixels were encoded tagged sRGB (the
  encoder's `skip`, for profiles with no native JXL form) comes back as a TIFF
  with the right pixel values but **no profile at all**, which programs show
  as sRGB. Decode with the version that wrote the file, or newer.
- The decoder reads it and then **removes** it from the TIFF it writes
  (`CLEANUP_XMP_ICC_MARKER`; `--no-icc-cleanup` keeps it).
- The JPEG transcoder **removes** it from the JPEG/PNG it decodes: a delivered
  file has its profile in the normal place. Without `--icc-profile`, that
  profile is this copy when the file carries one — also for a master whose
  pixels were encoded tagged sRGB, which used to come out labelled sRGB.
- A recompressor derivative with `--output-icc` **replaces** it with the target
  profile, so it always names the colour space the pixels are in. The sRGB
  profile the recompressor builds for `--output-icc sRGB` has a fixed creation
  date since v2.30.0 (13 Nov 2026), so the same derivative made on another day
  carries the same bytes; before, the header held the moment it was built.

### The encode record

Every JXL the toolkit writes also records how it was encoded, for example
`gen=2 | cjxl d=0.05 e=7 | cjxl d=0.7 e=7`. Each `cjxl d= e=` entry is one
encode, with its distance and effort, oldest first; `gen=` counts the lossy
ones: how many times the photo has lost quality. A file re-encoded from
another keeps the old entries and adds its own, so a copy made from a master
still shows where it came from. The recompressor reads the record to decide
what is worth doing: it asks before an encode that would only lose quality
(the same or a finer distance than the file already has) and before a third
lossy generation.

```
gen=2 | cjxl d=0.05 e=9 | cjxl d=3.0 e=9
```

One `cjxl d= e=` entry per encode, appended, never rewritten; `gen` is the
number of lossy generations. The recompressor reads it to refuse
counterproductive re-encodes and to guard repeated lossy generations
(`--on-regeneration`). The JPEG transcoder writes one for a lossy JPEG/PNG →
JXL (`gen=1 | cjxl d=1.0 e=7`); its lossless archive never (no XMP in a `jbrd`
container). A transcoder JXL written by v2.31.0 or older has none: the
recompressor counts it as one generation of unknown distance. The distance is
the one cjxl really encoded at: a lossy distance below what the installed
cjxl can encode is recorded as that floor (`--distance 0.01` is `d=0.05` with
libjxl 0.12 or newer, which encodes both the same; libjxl 0.11 encodes down to
0.01; a cjxl whose version cannot be read: the distance asked); an older
entry is never rewritten
([known issues](known_issues.md)). The distance is
written in fixed notation (`d=0.00001`; an older `d=1e-05` is still read). An
entry is only ever a whole `|` segment: a caption "cjxl d=1 e=7 was my export
setting" is your text.

**Where it lives:** at the end of the `Parameters` of the
`xmpMM:History` entry the write appends — the whole chain up to that write:

```
Parameters : jxl_recompressor: from image/jxl to image/jxl | gen=2 | cjxl d=0.05 e=9 | cjxl d=3.0 e=9
```

The newest entry that carries one is the file's record. `ENCODE_TAG_MODE` /
`--encode-tag` only adds a **visible copy**: none (`history`, the default;
`xmp` is its old name), Explorer's Comments (`comment`, XMP
`exif:UserComment`), the Title (`title`, after your caption in
`dc:Description` — where every version up to v2.23.x wrote it) or EXIF
Software (`software`). Files written before v2.24.0 keep the record in
`dc:Description` or Software: every script still reads it there, and the
next output made from such a file carries it in its History (and, with the
default, no longer in the Title).

`ENCODE_TAG_MODE = "off"` writes no record — its History entry ends with
`| no encode record`, so an older entry's record is not trusted again — and
strips any record the source carries.

## Markers in `XMP-dc:Relation`

Each row is a summary; a number such as ¹ points to the note under the table,
which has the details.

| Token | What it records | Written by | Removed by |
|---|---|---|---|
| `jxlphoto-src:<16 hex>` | **which file made this output** (a hash of its path) ¹ | encoder, decoder, transcoder; carried by a recompressor re-encode | derivatives; rewritten by `--restamp-moved` |
| `jxlphoto-srcsum:<16 hex>` | the same source's **content** (a hash of its bytes) | same as `src` | derivatives |
| `jxlphoto-stamped:adopt` | the `src` and `srcsum` of this JXL were **put on it later**, by `--provenance adopt`: they say which TIFF claimed it, not that it holds that TIFF ¹⁵ | encoder (`--provenance adopt`, since v3.0.0-beta2); kept by a recompressor re-encode | decoder, transcoder, derivatives; the encoder never takes it over from a TIFF |
| `jxlphoto-only:1` | this JXL was made by a run that **deletes its original**: it can be the photo's only copy, and every later run asks for a proof before it writes over it ¹⁶ | encoder, transcoder (a JXL encoded from pixels; never a JPEG archive), recompressor, each in a run with `--delete-source` (since v3.0.0-beta2); kept by a recompressor re-encode | derivatives, the decoder, every export; the encoder and the transcoder never take it over from their source |
| `jxlphoto-was:<SHA-256>` | the bytes of this whole JXL **before its record was written anew** after its folder was renamed: what was made from it until then still knows it by these. One for each time | encoder (`--restamp-moved`, since v3.0.0-beta2); kept by a recompressor re-encode | derivatives, the decoder, every export; the encoder never takes it over from a TIFF |
| `jxlphoto-origin:<v>` | what the **first** master was made from ² | encoder, transcoder, recompressor; carried by the decoder and derivatives | never |
| `jxlphoto-orientation:<n>` | the EXIF Orientation of the **JPEG** the photo came from ³ | recompressor; carried by the decoder and the encoder | transcoder |
| `jxlphoto-iccprofile:<base64>` | the **original ICC profile**, byte for byte ⁴ | encoder, recompressor, transcoder (lossy JPEG/PNG → JXL) | decoder, transcoder |
| `jxlphoto-depth:<8\|16>` | bit depth of the TIFF that was encoded | encoder | decoder |
| `jxlphoto-mpg:<id>` | the group a page of a split multi-page TIFF belongs to (a hash) | encoder | decoder |
| `jxlphoto-page:<n>` / `jxlphoto-pages:<n>` | page index / number of pages in the group | encoder | decoder |
| `jxlphoto-subfiletype:<n>` | the page's TIFF role (e.g. `4` = a scanner's IR/mask page) | encoder | decoder |
| `jxlphoto-extrasamples:<n>` | what the extra channel is (`0` = e.g. IR, `1`/`2` = alpha) | encoder | decoder |
| `jxlphoto-scan:raw` / `:final` / `:no` | the TIFF was a **film scan** (`no`: taken for a camera TIFF) ⁵ | encoder | decoder |
| `jxlphoto-tifftag:…` | a **private TIFF tag** exiftool cannot copy, and the IPTC block ⁶ | encoder; the transcoder's lossy JPEG → JXL (the IPTC block only) | decoder (written back as the tag), transcoder |
| `jxlphoto-droppedpage:…` | a **thumbnail page the encoder left out** of the TIFF ⁷ | encoder | decoder (rebuilt as a page) |
| `jxlphoto-grayscale` | the page was single-channel grey | encoder | decoder |
| `jxlphoto-thumb` | the page was the TIFF's embedded thumbnail | encoder | decoder |
| `jxlphoto-icc:inherited` | the page had no ICC of its own and used page 0's | encoder | decoder, recompressor derivatives |
| `jxlphoto-exif:inherited` | the page had no EXIF (ExifIFD, GPS) of its own and carries page 0's | encoder | decoder, recompressor derivatives |
| `jxlphoto-pixsum:…` | a hash of an exported file's image, so a file edited later is never overwritten ⁸ | decoder (TIFF), transcoder (JPEG/PNG) | the next decode or export; the encoder |
| `jxlphoto-derived:<recipe>` | this file is a **derivative**, and how it was made ⁹ | recompressor, transcoder (derivatives only) | decoder |
| `jxlphoto-reduced:<what>` | the decoder's TIFF is **not a full copy** of its JXL ¹⁰ | decoder (on the TIFF) | the next decode; the encoder |
| `jxlphoto-codesum:<32 hex>` | the JXL's **integrity record**: a hash of its picture data (its codestream), checked before the JXL is decoded, replaced or used as proof ¹¹ | encoder, recompressor, transcoder (a JXL encoded from pixels; never a JPEG archive) | the decoder and the transcoder's exports; each re-encode writes its own |
| `jxlphoto-leftout:<picture\|metadata>:<what>` | what this JXL **does not hold** of its source: `picture` (layers, pages, SubIFD images, an HDR gain map, a Motion Photo's video) or `metadata` only (a tag, a segment, a chunk) ¹⁴ | encoder, transcoder (a JPEG/PNG → JXL by its pixels); carried by a recompressor re-encode and its derivatives | the transcoder's `--sync` (an up-to-date JXL stays on the run's list); photo-backup v0.14.0 and newer (its contract's JP-25); the decoder and every JPEG/PNG export drop it |
| `jxlphoto-tagbox:<64 hex>` | the SHA-256 of the records of the JXL's **tag box**: the box and its mark must agree ¹³ | encoder (a master with a tag box); kept by a recompressor re-encode | the decoder, the transcoder's exports, a recompressor derivative; never carried into a derivative, a JPEG, a PNG or the decoded TIFF |
| `jxlphoto-pngchunk:<type>:<base64>` | a chunk of the **PNG** this JXL was made from that a JXL has no place for (resolution, date, significant bits, background, text) or its colour chunk, byte for byte ¹² | transcoder (PNG → JXL) | the transcoder's PNG export (written back as the chunk), every other export, the decoder |
| `jxlphoto-pngchunks:d<bits>c<type>:<types>` | the **PNG**'s bit depth, colour type and chunk types in their order ¹² | transcoder (PNG → JXL) | same as `pngchunk` |

**Notes**

1. **`jxlphoto-src`.** A hash of the source's full path
   ([what it reveals](#what-these-fields-reveal)). Written by the encoder (on
   the JXL), the decoder (on the TIFF) and the transcoder (on a JPEG/PNG → JXL
   re-encode and on a decoded JPEG/PNG); a recompressor re-encode carries it.
   Derivatives drop it; the encoder's `--restamp-moved` rewrites it after a
   folder rename.
2. **`jxlphoto-origin`.** One of `tiff8`, `tiff16`, `jpeg`, `png8`, `png16`,
   `png`, `jxl-lossy`, `jxl-lossless`, `jxl`. Absent = unknown (also every
   file written before v2.10.0).
3. **`jxlphoto-orientation`.** The EXIF Orientation (2–8) of the JPEG,
   recorded when a re-encode turns the pixels upright; a JXL made straight
   from a JPEG keeps it in its codestream instead. Written by the
   recompressor (re-encodes and derivatives of a JXL made from a rotated
   JPEG). The transcoder reads it to give a JPEG its original orientation
   back, and never leaves it in a JPEG/PNG.
4. **`jxlphoto-iccprofile`.** [Details](#the-icc-copy-jxlphoto-iccprofile).
   The encoder writes it when `EMBED_ICC_IN_JXL` is on. The recompressor
   moves it there from an old `CreatorTool`, and writes the target profile on
   an `--output-icc` derivative, or the profile of pixels it re-encoded
   tagged sRGB. The transcoder's lossy JPEG/PNG → JXL writes the source's
   profile when cjxl did not keep it as an ICC profile (a lossy encode
   describes sRGB, Display P3, Adobe RGB or a grey gamma in its own terms):
   a JPEG or PNG exported from that JXL, or a TIFF decoded from it, gets the
   original profile back.
5. **`jxlphoto-scan`.** A film scan is recognised by scanner software, an IR
   channel, or no Software tag and no camera EXIF; `raw` or `final` follows
   the encoder's `SCAN_SCOPE`. `no`: a TIFF with neither tag that the encoder
   took for a camera TIFF by its 160×120 thumbnail page. Read by the
   recompressor's `--on-scan` guard.
6. **`jxlphoto-tifftag`.** Two forms: `jxlphoto-tifftag:<code>:<type>:<hex>`
   and `jxlphoto-tifftag:<code>:<type>:<hex>:<II|MM>`. The bytes are the
   tag's as stored, in hex.
   - **Which tags:** private tags of the page that exiftool cannot copy (code
     32768 and up), up to 4 KB each; a larger one rides in the tag box (see
     the table above), up to 64 MB — none of a page's when one is larger —
     e.g. SilverFast's `35243`/`35244`. Never a tag that points to another
     place of the file (an IFD/IFD8 type, Kodak's IFD, Leaf's, Hasselblad's,
     Sony's SR2Private, Kodak's KDC IFD): the log names each one left out.
     Not carried: the padding Windows Photos reserves (`59932`).
   - **Three or four fields:** byte-sized types (BYTE, ASCII, SBYTE,
     UNDEFINED) have three. The **numeric** types (SHORT, LONG, RATIONAL,
     SSHORT, SLONG, SRATIONAL, FLOAT, DOUBLE, LONG8, SLONG8 — a program's own
     numeric tags; GeoTIFF's `33550`/`33922`/`34735` get a marker too, though
     exiftool copies those by itself and they came back before) have a fourth,
     the byte order of the TIFF the bytes come from (`II` or `MM`). The
     decoder writes the values back in the order of the TIFF it writes (a
     LONG8/SLONG8, a BigTIFF type, is left out of its classic TIFF with a
     warning). A decoder of v2.31.0 or older skips a four-field token (it
     takes only types 1/2/6/7).
   - **The IPTC block** (`33723`, [see below](#iptc-copied-into-the-xmp)):
     accepted whatever its declared type (exiftool writes it as a LONG array),
     stored with type `7` (UNDEFINED), **carried whole whatever its size**
     (v2.31.0 and older left out a block over 4 KB), and kept when another tag
     of the page is too large.
   - **The Photoshop image resources** (`34377`, since v2.28.0): carried as a
     marker up to 4 KB (most are a 28-byte caption digest); a Lightroom or
     Photoshop TIFF's, which holds a preview, rides in the tag box up to
     64 MB. A larger one is left out, said per file and by a WARNING at the
     end of the run (a delete keeps such a TIFF) — and the IPTC stream inside
     it rides as the `33723` token when the page has no IPTC tag of its own.
   - **Copies:** a JXL copy made by the recompressor keeps these tokens; a
     JPEG or PNG does not (v2.28.0). The decoder writes each one back as the
     tag itself.
7. **`jxlphoto-droppedpage`.** The full form is
   `jxlphoto-droppedpage:<index>:<W>x<H>:<bits>:<samples>:<SubfileType>`.
   - **When:** a thumbnail page the encoder left out of the TIFF it archived
     (a Capture One export's preview, `THUMBNAIL_DROP_SOFTWARE`, or
     `--thumbnail-mode exclude`), recorded on the JXL of the TIFF's main page.
     Only a grey or RGB page that is not JPEG-compressed; never the JPEG
     preview the decoder itself adds to a TIFF it writes (that page is not
     the original's, and the decoder makes it again).
   - **The fields:** the page's index in the TIFF (from 0), its width and
     height in pixels, its bits per sample (`8` or `16`), its samples per
     pixel (`1`–`4`) and its NewSubfileType (`1` = reduced image). A record
     with other values or another number of fields is skipped.
   - **Decoding:** nothing of the page itself is kept. The decoder rebuilds a
     page of that size, depth, colour samples and SubfileType from the main
     image, at that index, without a profile and in sRGB as Capture One's is
     (not identical to the original, which nothing compares): a colour page
     is converted to sRGB; a grey one keeps its values. A decoder of v2.31.0
     or older does not know the record: its TIFF has one page less, and the
     record stays in that TIFF's `dc:Relation`, where it does nothing (the
     encoder drops it at the next encode).
   - Reveals nothing but the size of a preview. A JXL copy made by the
     recompressor keeps it; a JPEG or PNG does not.
8. **`jxlphoto-pixsum`.** Two forms. `jxlphoto-pixsum:<pages>:<md5>` on a
   TIFF the decoder wrote (a hash of its pixels); `jxlphoto-pixsum:c1:<md5>`
   on a JPEG/PNG the transcoder exported from a JXL (a hash of its coded image
   data). Reveals nothing (a hash). Replaced by the next decode or export;
   removed by the encoder and by a lossy JPEG/PNG → JXL. It can still ride
   inside a JXL, unread: a lossless JPEG archive (jbrd) keeps the JPEG's own
   XMP byte for byte, token included, and the recompressor's re-encode of
   such an archive (`--jbrd-policy convert`) carries that XMP into a normal
   JXL. No reader takes it from a JXL: the decoder and the transcoder drop an
   inherited one and write their own.
9. **`jxlphoto-derived`.** The recipe, in order: the target profile (or
   `keep`; `grey` for a grey master a conversion was asked for — a grey image
   is never converted), `@long<px>`/`@short<px>`/`@pct<n>` (`+up` when
   upscaling was allowed), `+<sharpen>`; then, in the recompressor,
   `/d<d>e<e>` (`s` when cjxl streamed); in the transcoder's JPEG
   `/q<quality>` and `/upright` (an upright JPEG); in its PNG `/b<depth>`. A
   part a file written by v2.31.0 or older lacks is never compared. Examples:
   `sRGB@long2048+screen/d3e9`, `sRGB@long2048+screen/q70`.
10. **`jxlphoto-reduced`.** One token per reason: `depth8` (`--depth 8` of a
    deeper master), `matrix` (`--matrix`), `basic` (`--basic` replaced the
    profile the master carries), `a2b` (a scanner profile without a B2A table
    stored as a lossy ICC blob: the colours are an approximation),
    `target-icc` (converted to another profile), `exif` (a later page's
    EXIF tag, its maker note, could not come back: said per file as
    `Not carried into the TIFF`), `none` (`--none`). The TIFF keeps its
    `src`/`srcsum` (it is still the decoder's output), but a later
    `--delete-skipped` never deletes the JXL on its strength, and the encoder
    never writes the TIFF over that JXL. Reveals nothing
    beyond the option used. Replaced by the next decode; the encoder never
    carries it into a master made from that TIFF.
    A `--none` TIFF has no `src`/`srcsum`: its one mark holds both ids,
    `jxlphoto-reduced:none:<src>:<srcsum>`, those of the JXL it was decoded
    from, and it is the only XMP in the file.
11. **`jxlphoto-codesum`.** The first 32 hex digits of a SHA-256 of the JXL's
    codestream: the whole file when it has no container, else its `jxlc` box
    or its `jxlp` boxes joined (without their index). Metadata and the order
    of the boxes do not change it: an ExifTool edit, the toolkit's box
    reorder and its Explorer thumbnail leave it valid. Written in the same
    ExifTool call as the other marks, and read back after the file's last
    change (a new JXL that does not carry its own is that file's error).
    - **Checked** before a JXL is decoded (decoder, transcoder,
      recompressor), replaced in place, or taken as proof that its source is
      archived (`--delete-skipped`, adoption), and before the recompressor
      refreshes its thumbnail or the encoder restamps it. A record that
      names other picture data is an `ERROR` ("its picture data does not
      match its integrity record (changed or damaged since, or the record
      is)": a bit changed on the disk, in the picture data or in the record
      itself, or another program that re-encoded the file and kept its
      XMP): nothing is decoded
      from that file, it is never replaced, and nothing is deleted on its
      word. A record that cannot be checked (the file locked or cut short)
      is treated the same way.
    - **A sound file with a record that is not its own:** a version before
      v2.31.1, or an editor that keeps the XMP, copies a master's record
      into the file it writes from that master. The file is refused like a
      damaged one; [messages](messages.md#a-file-was-refused)
      says how to remove the record.
    - **Without it** (every JXL written before v2.31.1, another program's,
      `--strip`): the file is used as before, and a line at the end of the
      run counts such files ([known issues](known_issues.md)). A JPEG archive
      (jbrd) never carries one: its XMP is the JPEG's own, and the JPEG it
      rebuilds is its proof.
    - **Copies:** a recompressor re-encode or derivative and a transcoder
      JPEG/PNG → JXL write their own; a TIFF, JPEG or PNG made from a JXL
      carries none. Reveals nothing (a hash of the picture data of a file you
      already have).

12. **`jxlphoto-pngchunk` / `jxlphoto-pngchunks`.** A PNG converted to JXL
    (`--force-convert`) keeps its picture, EXIF, XMP and colour in the JXL
    itself; the chunks a JXL has no place for -- `pHYs` (resolution),
    `tIME` (date), `sBIT` (significant bits), `bKGD` (background colour) and
    text chunks other than the EXIF and XMP -- ride as one token each, in
    the PNG's order, up to 4 KB of chunk data in all, and so do its colour
    chunks (`sRGB`, `gAMA`, `cHRM`, `cICP`). A PNG exported from that JXL
    (`--format png`, not a derivative) gets them back as chunks, and loses
    the colour chunks djxl writes that the PNG did not have; a chunk that
    does not fit the export (an `sBIT` of another depth, a `bKGD` of another
    colour type) is said in an INFO line. A chunk past the 4 KB, an unknown
    or private chunk, or data after the PNG's end is carried by nothing: the
    run says so per file and never deletes that PNG. Reveals what the PNG's
    chunks hold (a text chunk may name the program or the author).
13. **`jxlphoto-tagbox`.** The tag box (see the table above) is a box of its
    own, outside the XMP, and a program that rewrites the file may drop it,
    empty it or change it without a word (ExifTool's `-all=` removes it).
    So the master also names it in its XMP: the SHA-256 of its records, the
    same value as the box's first line. A JXL whose mark has no box, whose
    box has no mark, or whose box holds other records than the mark names
    is never decoded into a TIFF, replaced, recompressed or deleted on its
    strength: the decoder's group is an `ERROR` and the JXL is kept, a
    recompression is the file's error (a re-encode must hold the same box
    and mark), and the encoder's `--delete-skipped` keeps the TIFF. A
    16-bit PNG export never deletes a master with a tag box at all: a PNG
    has no place for those tags. Reveals nothing the box does not hold.
    `exiftool -all=` (or any "strip all metadata") removes the box AND the
    mark: nothing of those tags is then left in the JXL, and nothing can
    tell it ever had them. The encoder's overwrite guard and its delete
    gate keep the TIFF of such a master; keep the TIFF yourself before you
    strip a master this way. Versions before 2.31.1 read neither the box nor the mark (see
    [known issues](known_issues.md)).
14. **`jxlphoto-leftout`.** One token per thing the conversion found the JXL
    does not hold: `picture:` for part of
    the picture (`photoshop-layers`, `pages`, `subifd-images`,
    `subifd-unchecked`, `gain-map`, `motion-photo`, `data-after-picture`,
    `hidden-rows`),
    `metadata:` for the rest (`tifftag-51169`, `photoshop-resources`,
    `dng-private-data`, `com-comment`, an APP segment, a PNG chunk, a maker
    note that could not be written with its offsets right, and
    `maker-note-unreadable`: the JXL holds that note as stored, but a decode
    may not give it back). The
    source of such a JXL is never deleted by its conversion, and the JXL is
    on the run's list of imperfect outputs
    ([the list](guide_delete_safely.md#the-list-of-imperfect-outputs)); the
    mark keeps it on that list in a later run that finds the JXL up to date.
    What the metadata check reports only after the last write (an XMP field
    copied by name, an EXIF tag ExifTool rewrote) is on the list but not in
    the mark. Never in a JPEG archive (`jbrd`), which holds the whole JPEG.
    The decoder and the transcoder's JPEG/PNG exports drop it: a decode is
    not that source's archive. Written since v2.31.2; reveals only what
    the source held.
15. **`jxlphoto-stamped`.** Written with the `src` and `srcsum` that
    `--provenance adopt` puts into a JXL that is there already. Before a TIFF
    is deleted for such a JXL, in any run, its picture is compared again
    ([why](behavior_and_limitations.md#a-mark-that-was-put-on-a-jxl-later-deletes-nothing)).
    The stamps of earlier versions carry no word of their own; they are told
    by the History and by the order of the marks. Those versions carry the word
    along into what they make from the JXL and do nothing else with it.
    Reveals nothing.
16. **`jxlphoto-only`.** Written with the picture, never into a JXL that is
    finished, so not by a run that only finds its JXL there
    (`--delete-skipped`). It is not taken off when a gate keeps the original
    after all. What takes it off is a new encode of the photo from a file that
    stays. [What it does](behavior_and_limitations.md#another-photo-of-the-same-name).
    Versions before v3.0.0-beta2 read, decode and copy such a JXL as any other
    and do not ask; they carry the word along into a TIFF, a JPEG, a PNG or a
    copy, where nothing reads it, and what a newer version makes from those
    drops it.
    Reveals that the original was deleted, or was to be.

The decoder removes the tokens that describe the JXL (page structure, depth,
the derivative recipe, the private tags it writes back, its integrity
record), so a TIFF it writes
reads like an ordinary TIFF, plus its own `src`/`srcsum`/`pixsum` (and
`reduced` when the decode is not a full copy) and the carried `origin` and
`orientation`.

## IPTC copied into the XMP

A JXL has no IPTC box. When the source TIFF has an IPTC block (tag 33723), the
encoder does two things: it copies these IPTC fields into the XMP, and it keeps
the whole block in a `jxlphoto-tifftag:33723` marker so the decoder can write
the identical bytes back. An IPTC block that lives only inside the Photoshop
image resources (tag 34377; Sony's Edit writes it there) is copied into the XMP
the same way. The transcoder's lossy JPEG to JXL copies the same fields into
the XMP too, and keeps its whole IPTC record (the APP13 segment's IIM data)
in the same `jxlphoto-tifftag:33723` marker: a TIFF decoded from that JXL
gets it as its IPTC block. A JPEG or PNG exported from it does not (it
carries the fields in its XMP).

The copy only fills what the XMP lacks: a field (or a list, such as the
keywords) the XMP already holds is never replaced, and nothing goes into the
EXIF (the IPTC has a date, not a time).

| IPTC | XMP |
|---|---|
| Keywords | `dc:Subject` |
| Caption-Abstract | `dc:Description` |
| By-line | `dc:Creator` |
| ObjectName | `dc:Title` |
| CopyrightNotice | `dc:Rights` |
| Headline, City, Province-State, Country-PrimaryLocationName, Credit, Source, SpecialInstructions | `photoshop:` Headline, City, State, Country, Credit, Source, Instructions |
| Country-PrimaryLocationCode, Sub-location | `Iptc4xmpCore:` CountryCode, Location |
| DateCreated | `photoshop:DateCreated` |

Urgency, CodedCharacterSet, ApplicationRecordVersion, DigitalCreation* and
TimeCreated are not copied into the XMP. The marker keeps the whole IPTC
block whatever its size (300 Japanese keywords make a block of 7 KB), so the
fields the table leaves out (Writer-Editor, By-lineTitle, ...) come back in
the decoded TIFF; masters written by v2.31.0 or older did not keep a block
larger than 4 KB as a marker, and only the fields above survived. An IPTC block that lives only inside
a Photoshop block too large to carry rides as the `33723` marker. The text is
read with the block's own CodedCharacterSet, as exiftool does.

Like the other private-tag markers, the IPTC marker travels with the XMP: a
recompressed JXL copy carries it, and only the decoder turns it back into the
tag. A JPEG or PNG the transcoder decodes does not carry it, so a 16-bit PNG
never replaces (deletes) a master that carries such a marker: once the TIFF is
gone, the master is its only copy. It holds what the TIFF's IPTC block held,
nothing more; an export from Capture One has a block of about 100 bytes (a
marker of some 200 characters).

## Processing history (xmpMM:History)

The standard XMP field for "what software did what" (Lightroom, Photoshop and
Capture One write it too). Every output gains exactly ONE entry, appended after
the entries the file already had — one that a Capture One export wrote, then a
master encoded by the toolkit, then its recompression:

```
Action        : converted
When          : 2026:11:06 10:17:11+09:00
SoftwareAgent : jxl-photo 2.24.0 (https://github.com/rsilvabr/jxl-photo)
Parameters    : jxl_tiff_encoder: from image/tiff to image/jxl | gen=1 | cjxl d=0.05 e=7

Action        : converted
When          : 2026:11:14 13:02:40+09:00
SoftwareAgent : jxl-photo 2.30.0 (https://github.com/rsilvabr/jxl-photo) with libjxl 0.12.0
Parameters    : jxl_recompressor: from image/jxl to image/jxl | gen=2 | cjxl d=0.05 e=7 | cjxl d=0.5 e=7
```

`Action` is `derived` for a derivative (`--output-icc`, `--resize-*`,
`--sharpen`); the script that actually ran writes the entry, so files written by
different releases each name their real version. Since v2.30.0 the
`SoftwareAgent` also names the **libjxl version of the codec that made the
file** — cjxl for a JXL, djxl for a TIFF, JPEG or PNG decoded from one — as
`cjxl --version` / `djxl --version` report it (asked once per run, never per
file); it is left out when that version cannot be read. The same encode
record does not always mean the same file in two libjxl versions (0.12 encodes
every distance below 0.05 as 0.05; 0.11 did not), so this says which one it
was. Nothing reads it back. Since v2.24.0 the entries the
encoder and the recompressor write end with the encode record
([above](#the-encode-record)), which the recompressor's policies and the `gen=`
calculation read; nothing else in the History is read back. Entries written
before v2.24.0 end after the MIME types, as `from image/tiff to image/jxl`.
`exiftool -struct` shows every `|` of the record doubled (`||`): that is how a
structure escapes it, not what is stored. Read it with:

```
exiftool -struct -XMP-xmpMM:History file.jxl
```

## Derivatives

A derivative is a recompressor or transcoder output made with `--output-icc`,
`--resize-*` or `--sharpen`, and a transcoder JPEG/PNG with its colour
converted (`--to-srgb`, `--icc-profile`; such a file written by v2.30.x or
older carries the master's `jxlphoto-src`/`srcsum`). It keeps everything the
master had, its EXIF in the master's byte order, except:

- `jxlphoto-src` / `jxlphoto-srcsum` are **removed** — a 2048 px copy must
  never prove the master is archived;
- `jxlphoto-derived:<recipe>` is added;
- the master's `jxlphoto-codesum` is **replaced** by the derivative's own (a
  JXL); a JPEG/PNG carries none;
- the tag box and its `jxlphoto-tagbox` mark are **removed** (only the
  decoder writes those tags back);
- the pixel dimensions are corrected when it was resized;
- the `jxlphoto-iccprofile` token names the target profile (recompressor
  `--output-icc`); a transcoder JPEG/PNG carries none.

## Where nothing is written

- **JPEG → JXL lossless (the `jbrd` reconstruction container)**: no XMP at all.
  Adding any breaks `djxl --reconstruct_jpeg`, the bit-exact way back to your
  JPEG, so no script writes one there: the encoder's `--provenance adopt` and
  `--restamp-moved` refuse a `jbrd` archive, and a file that cannot be read
  is never taken for a non-archive. The proof of origin lives in `checksums.md5`, a file next to the
  outputs, instead. (`jxlphoto-lock` is not a mark of any photo either: it is
  the text inside `checksums.md5.lock`, the short-lived file that keeps two
  writers of that list apart, deleted after each line.)
- **JXL → JPEG bit-exact reconstruction**: the JPEG comes back byte for byte.
- **Verbatim copies** in the recompressor (a `jbrd` file kept as it is, or a
  re-encode that was not smaller): the bytes are the source's.
- **`--strip`** (encoder): no metadata, except the encode record (its
  History entry, plus the visible copy of `ENCODE_TAG_MODE`); with `"off"`,
  only a History entry that says there is none. No integrity record either:
  such a master is used like one written before v2.31.1.

All of the cases above gain no `xmpMM:History` entry either, for the same
reason: the jbrd container and the bit-exact JPEG come back byte for byte, a
verbatim copy's bytes are the source's, and `--strip` writes no XMP. The
decoder's ICC strategy `none` (`--none`) writes no XMP to the TIFF but the
mark that it is a reduced copy (note 10), so no History entry there too.

## What these fields reveal

- **No path in clear text.** `jxlphoto-src` is the first 16 hex digits of a
  SHA-256 of the source's full, normalised path. It cannot be turned back into
  the path. What it *can* do is **confirm a guess**: whoever has the file and
  knows your folder layout can hash a candidate path and compare. On a real
  master from 2024, the right path was the 1st hit among 48 guesses built from
  the year, the event folder and the export subfolders — but only because the
  guesses already contained the exact event name. `jxlphoto-srcsum` likewise
  only confirms a file you already have.
- **Guessing works on the whole path, never letter by letter.** A path with
  one wrong character hashes to something completely different, so there is
  no partial hit to build on, and trying every possible name is out of reach
  for anything longer than a few characters. A dictionary attack is not: the
  photo's own date, its file name and a typical folder layout leave only the
  event text unknown, and a graphics card tests billions of candidates a
  second. A one-word event name falls in under a second, two words from a
  long list of place names in minutes; three free words and a status tag
  take decades. The hash hides a path from a casual reader, not from someone
  determined who guesses well.
- **The path is hashed as it is.** Photos under your user profile
  (`C:\Users\<name>\Pictures\...`) put the user name into what is hashed:
  not readable, but part of what a guess has to get right. `jxlphoto-mpg`
  (split multi-page TIFFs) is built from the path too.
- **The file name itself** usually says more than any field: an encoder output
  keeps the TIFF's name.
- **Derivatives carry neither hash.** They do carry the encode record (so the
  master's distance is visible), the recipe, the origin, the bit depth and the
  ICC profile.
- **What comes from your camera and raw developer is copied as is**: camera
  and lens serial numbers, the owner / artist name set in the camera, GPS,
  ratings, labels. GPS and the capture time say far more about where and
  when than any hash. To keep them out of shared files,
  remove them in the export recipe there; the toolkit does not filter them.
- **`xmpMM:History` names the tool, its version, the repository link, the
  libjxl version of the codec (since v2.30.0) and the time of each
  conversion.** It never names a file, a folder, a user name or a computer
  name.

A master and its mobile derivative as v2.24.0 writes them with the default
`--encode-tag` (camera fields left out; `comment` would add the same record as
`UserComment`, and files from v2.23.x and older have it as `Description`):

```
16B_JXL/DSC_2290_ProPhoto-g22_v1.jxl
  Relation          : jxlphoto-depth:16, jxlphoto-origin:tiff16, jxlphoto-src:b9cf20e1422140c1, jxlphoto-srcsum:e6317b596c1e840d, jxlphoto-iccprofile:<base64, 1580 chars: LargeRGB-elle-V4-g22>
  HistoryParameters : jxl_tiff_encoder: from image/tiff to image/jxl | gen=1 | cjxl d=0.05 e=9
  CreatorTool       : Capture One Windows

JXL_mobile/DSC_2290_sRGB_v1.jxl
  Relation          : jxlphoto-depth:16, jxlphoto-origin:tiff16, jxlphoto-derived:sRGB/d3e9, jxlphoto-iccprofile:<base64, 812 chars: sRGB>
  HistoryParameters : jxl_tiff_encoder: from image/tiff to image/jxl | gen=1 | cjxl d=0.05 e=9, jxl_recompressor: from image/jxl to image/jxl | gen=2 | cjxl d=0.05 e=9 | cjxl d=3.0 e=9
  CreatorTool       : Capture One Windows
```

## Checking a file yourself

```
exiftool -XMP-dc:Relation -XMP-dc:Description -XMP-exif:UserComment -EXIF:Software file.jxl
exiftool -XMP-xmpMM:HistoryParameters file.jxl
exiftool -s3 -XMP-xmp:CreatorTool file.jxl
exiftool -struct -XMP-xmpMM:History file.jxl
```

The Relation line includes the base64 profile, so it is long. A file written
up to v2.18.x shows that block in `CreatorTool` instead.

`tests/test_metadata_doc.py` fails when a script gains a `jxlphoto-*` token
that this page does not list.

← [JXL Photo](../README.md) · [All pages](README.md)

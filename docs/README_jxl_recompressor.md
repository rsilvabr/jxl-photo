# jxl_recompressor.py

Batch **JXL → JXL**: makes a new JXL from one this toolkit wrote, keeping its
ICC copy (`jxlphoto-iccprofile`), EXIF/XMP/IPTC metadata, provenance markers
(`jxlphoto-*`) and multi-page group markers. Two uses:

- **Copies from the masters** — a lighter 16-bit file, a colour-converted one
  (sRGB, Adobe RGB) or a resized and sharpened one, re-made by itself when the
  master changes ([Derivatives](#derivatives-colour-conversion-resize-and-sharpening));
- **Shrinking an archive** — taking `d=0.05–0.1` masters to `d=1.0` when
  storage runs short, in **one** generation of loss, not several.

## Requirements

- **cjxl / djxl** — [libjxl releases](https://github.com/libjxl/libjxl/releases), on PATH
- **exiftool** — [exiftool.org](https://exiftool.org), on PATH (metadata never round-trips through cjxl; it is copied with exiftool)
- **numpy + imagecodecs** — needed for `--verify-roundtrip` and, since
  2.31.1-dev6, for every run that deletes its sources or replaces them in
  place (`VERIFY_ROUNDTRIP`)
- **ImageMagick + Pillow** — only needed for derivatives (`--output-icc`, `--resize-long/-short/-percent`, `--sharpen`)

## Quick start

```powershell
# The easy way — a folder, outputs in recompressed_jxl/ next to the sources
py jxl_recompressor.py D:\Photos\Archive --mode 1 --distance 1.0

# Single file to a specific output folder
py jxl_recompressor.py photo.jxl D:\Smaller --mode 0 --distance 2.0

# Recursive, mirroring the tree: each subfolder gets its own JXL_recompressed/
py jxl_recompressor.py D:\Photos\Archive --mode 3 --distance 1.0

# Recursive into a flat folder (mode 2 writes everything into the output root)
py jxl_recompressor.py D:\Photos\Archive D:\Photos\Archive_small --mode 2 --distance 1.0

# Sync an interrupted run — only recompress sources newer than their output
py jxl_recompressor.py D:\Photos\Archive --mode 1 --distance 1.0 --sync

# See what would happen, touching nothing
py jxl_recompressor.py D:\Photos\Archive --mode 1 --distance 1.0 --dry-run
```

## How it decides what to do with each file

Every JXL written by this toolkit records its encoding parameters as an
append-only lineage chain (`gen=N | cjxl d=X e=Y | cjxl d=... e=...`; since
v2.24.0 at the end of its xmpMM:History entry, before that in
XMP-dc:Description, or in EXIF Software with `--encode-tag software`). The
recompressor reads the History first, then the two older fields. `gen=N` is the number of **lossy** generations the
file has been through (a `d=0` entry is recorded but does not count). The
recompressor reads that record and compares it against the request:

| Situation | Category | Default action |
|---|---|---|
| Source lossless (`d=0`), request lossy | **ok** — first lossy generation, best possible quality at that distance | recompress |
| Source lossless, request lossless with **higher** effort | **ok** — same pixels, smaller file | recompress |
| Source lossy at `d_old`, request `d_new > d_old` | **ok** — a genuinely smaller target | recompress |
| Request `d_new == d_old` (any effort) | **downgrade** — buys nothing but a generation of loss | `ask` |
| Request `d_new < d_old` | **downgrade** — quality cannot be recovered; the file only grows | `ask` |
| Lossless → lossless with effort ≤ recorded | **downgrade** — same pixels, no gain | `ask` |
| No `cjxl d=/e=` record found | **unknown** | `convert` |
| **`gen >= 2` and the request is lossy** | **regeneration** — a REPEATED lossy re-encode, on top of generations the file already carries | `ask` |
| **A film scan and the request is lossy** (v2.17.0) | **film scan** — see [Film scans are not re-encoded lossy](#film-scans-are-not-re-encoded-lossy---on-scan) | `copy` |

The **regeneration** row is independent of the others and fires *in addition*
to them. The threshold is `gen >= 2`, not `>= 1`: every lossy JXL this
toolkit's own encoder produces is born at `gen=1`, so guarding at 1 would turn
the recompressor's main use case — taking the encoder's `d=0.1` previews to
the final `d=1.0` archive — into an `ask` that silently skips everything on
unattended runs. The first recompression of an encoder output is expected;
the guard exists for the **second** lossy re-encode onwards. Measured on real
files, each extra lossy generation costs ~0.2–0.6 dB of PSNR on top of what
the byte reduction alone costs (at a fixed file size, and growing with the
number of generations), and the recorded nominal `d` stops describing the
result: a 19-generation chain of small steps landed 9 dB below a single
direct encode at the same file size (nominal d≈1.5, perceptual quality of
d≈4–7). `d_new > d_old` cannot see this — it compares
one step at a time, so a slow drip of `d=0.1 → 1.0 → 1.5 → 2.0` runs years
apart passes every check while the image degrades. The `gen=` count is what
closes that hole. A lossless request (`d=0`) does not fire it: a lossless
step adds no loss, so there is no new generation to warn about. When
regeneration and downgrade both apply, the more conservative action wins
(skip > copy > ask > convert).

The `gen=` count only covers the encodes this toolkit recorded; a first master
that already came out of a lossy step counts as **one hidden generation**.
Origin `jpeg` (a JPEG master), `jxl-lossy` (a third-party JXL `jxlinfo` read as
lossy) or plain `jxl` (unknown — treated as lossy, the side that only asks)
therefore meets the guard at `gen=1`: the file is treated as `gen=2`, and an
unattended run resolves the `ask` as *skip*. The stored `gen=` never changes —
the hidden generation exists only for this decision. `tiff8`/`tiff16`,
`png8`/`png16`/`png` and `jxl-lossless` sources are unaffected.

A lossy JXL that `jxl_jpeg_transcoder.py` wrote before 2.31.1-dev10 has no
encode record (since then it has one): its History entry names the
transcoder, it carries `jxlphoto-src`, and nothing records its distance. Such
a file counts as **one more hidden generation**, of unknown distance (the
owner's decision #24) — on top of its `jpeg` origin, so its first lossy
recompression meets the guard — and the record the recompression writes
starts above it (`gen=2`, never `gen=1`).

### Film scans are not re-encoded lossy (`--on-scan`)

A film scan is never re-encoded **lossy** unless you ask: by default it is
copied verbatim (`ON_SCAN = "copy"`), whatever its current distance. A scan
can only be redone by scanning again, a "final" scan is often the only copy
left, and the heavy processing a raw negative gets later (inversion, curves)
magnifies a loss that is invisible in the file — a raw negative recompressed
to `d=0.3` showed it clearly. A lossless request is never affected, and
neither are derivatives (colour conversion, resizing, sharpening): they
never replace the master.

A JXL counts as a film scan when the encoder marked it
(`jxlphoto-scan:raw` / `jxlphoto-scan:final`, since v2.17.0), when it is the
IR page of a split scan (`jxlphoto-subfiletype:4`), when its Software tag
names a program in `SCANNER_SOFTWARE` (the same list as the encoder's), or
when it was made from a TIFF (`jxlphoto-origin:tiff8`/`tiff16`) that had
neither a Software tag nor camera EXIF (lab scans, Epson Scan) — the last
three cover masters archived before the marker existed. A master marked
`jxlphoto-scan:no` (the encoder took its tagless TIFF for a camera's, by its
160×120 thumbnail page) is never a scan.
`--scan-scope raw` (`SCAN_SCOPE`) protects raw scans only and lets final
ones be recompressed; a scan without the marker then counts as raw. The guard
is independent of the other policies: the more conservative action wins.

The policies are configurable (`--on-downgrade`, `--on-regeneration`,
`--on-unknown`, `--on-scan`, and the matching settings in the script header).
Each accepts:

- **ask** — one batch prompt before the run (interactive only; unattended
  runs treat it as *skip* — fail closed)
- **copy** — copy the original JXL **verbatim** (zero generation loss)
- **skip** — leave the file out of the run
- **convert** — re-encode anyway

### Planning takes a while on a hard disk

All of this is decided **before** the first file is converted. The run reads
each source's record with exiftool, walks its boxes for a `jbrd`, and checks
the existing outputs. Every file is opened at least twice. On a hard disk that
costs roughly 0.15–0.25 s per file: a folder of 3 327 JXLs once planned for
13 minutes before the first `[1/N]` line. The log says so as it starts, counts
the records while it reads them, with an estimate of the time left (quiet when
they come fast, then at a growing interval, like the folder scan), and its last planning line says where the time
went. At the rate measured on a 20 TB SATA hard disk:

```text
Planning 1355 file(s): reading each one's encode record and checking for a jbrd box — on a hard disk this can take several minutes...
  Encode records: 100/1355 read (18s, ~4m left)
  Encode records: 200/1355 read (35s, ~3m left)
  Encode records: 300/1355 read (53s, ~3m left)
  Encode records: 400/1355 read (1m10s, ~3m left)
  Encode records: 600/1355 read (1m46s, ~2m left)
  Encode records: 800/1355 read (2m21s, ~2m left)
  Encode records: 1200/1355 read (3m31s, ~27s left)
Planned in 3m58s (up-to-date check 0s, encode records 3m58s, jbrd check 0s, output checks 0s)
```

Practically all of it is the exiftool read of each file's record. The `jbrd`
walk that follows finds the same files already in the system's cache.

**A sync plans only what it will process.** A file whose output already
exists and is newer than the source is skipped whatever its record says, so
it is set aside first, from the two files' dates alone, and never read:

```text
1290 file(s) already up to date at the destination: skipped without reading them
Planning 65 file(s): reading each one's encode record and checking for a jbrd box — ...
```

A derivative run (`--output-icc`, `--resize-long` and the other resize flags,
`--sharpen`) still reads the
existing derivatives' `jxlphoto-derived` label first (one exiftool read per
output) to see whether the recipe or the distance/effort changed; only its
own derivatives with nothing to re-derive are set aside. Runs that delete
(`--delete-source`), `--overwrite` and in-place runs (mode 8, mode 0 without
an output folder) plan every file, as before.

### JXLs transcoded from JPEG (jbrd box)

A JXL produced by `jxl_jpeg_transcoder.py` carries a **jbrd box**: the
original JPEG is bit-exact recoverable from it (`djxl --reconstruct_jpeg`),
and `checksums.md5` binds those bytes for the transcoder's delete gates.
Recompressing destroys both, so these files default to **copy** verbatim,
whatever distance you asked for. `--jbrd-policy convert` overrides this —
logged per file, because the JPEG recovery is gone for good.

When the JXL was made from a rotated JPEG its codestream carries the
orientation, and a re-encode applies it to the pixels: the output's EXIF
Orientation is set to 1 (and XMP `tiff:Orientation` removed) so a viewer does
not turn the picture a second time, and the JPEG's own value is recorded
once as `jxlphoto-orientation:<n>` in `dc:Relation` — the transcoder reads it
to give a JPEG its original orientation back
([details](README_jxl_jpeg_transcoder.md#a-jxl-made-from-a-rotated-jpeg)).
The orientation is read with `jxlinfo` (it ships with libjxl) or, without
it, from the JXL's header; a verbatim copy is untouched.

### Profiles with no native JPEG XL form (scanner profiles, table curves)

JPEG XL describes most working spaces natively (sRGB, AdobeRGB, ProPhoto,
gamma curves). A profile it cannot describe — tone curves stored as tables,
scanner LUT profiles such as a film scanner's `SFprofT` — survives only as
an embedded "ICC blob", and a **lossy** file carrying one decodes as LINEAR
sRGB. Converting back into the profile is only approximate, and for an input
profile with A2B tables but no B2A (scanner profiles) it is plainly wrong:
on a real scan the first recompression of a lossless master came back at
27 dB through the decoder, the second at 18 dB (the 2026-10-08 audit). So,
like the encoder's default:

- a source whose profile has no native form is decoded in its own space and
  re-encoded **tagged sRGB with the real profile in XMP** (the
  `jxlphoto-iccprofile` item, the encoder's "skip") — the toolkit's decoder assigns it back; other
  viewers show the numbers as sRGB, exactly as for an encoder "skip" file.
  The same applies to the final encode of a derivative. Whether a profile has
  a native form is probed once per run on a 16x16 image;
- a source that already IS a lossy ICC blob is **never re-encoded**: it is
  copied verbatim (`COPY (lossy ICC blob)`; in place it is left as it is);
- a profile with A2B tables and no B2A is never a conversion **target**: a
  "keep" derivative (resize/sharpen without `--output-icc`) of a lossy-blob
  file with such a profile is refused, and so is `--output-icc` naming one.

`jxlinfo` (shipped with libjxl) is used to skip the extra decode for files
whose colour space is native; without it every file takes the careful route.

### Keep-smaller safety net

After every re-encode the sizes are compared. If the new file is **not
smaller** than the source (already well-compressed content, very high
effort request, …), the output is replaced by a verbatim copy of the
source — same bytes, zero generation loss. In in-place runs the original
is simply kept. Disable with `--no-keep-smaller`.

## Metadata

cjxl cannot be trusted to carry metadata across a JXL→JXL re-encode (older
builds drop it; cjxl 0.12 carries Exif/XMP, but Brotli-compressed),
so the script copies it explicitly with exiftool (`-tagsfromfile`, EXIF/XMP/IPTC),
**appends** the new `cjxl d=/e=` parameters to the lineage chain (the old
entries stay — the chain is the history the regeneration guard reads), and
preserves the provenance markers (`jxlphoto-src:`, `jxlphoto-srcsum:`,
multi-page `jxlphoto-mpg:`, …) verbatim — an archive made by
`jxl_tiff_encoder.py` stays provable as-is.

Since 2.31.1-dev10 the source's **other boxes come back** too, byte for byte
(cjxl rewrites the file and kept only Exif and XMP: a box another program
wrote was gone without a word). Left out, each with a WARNING naming it: the
boxes that describe the OLD codestream — `jbrd` (rebuilds the original JPEG
from it), `jhgm` (an HDR gain map), `jumb` (JUMBF/C2PA: its signature covers
the old file) and `jxli` (a frame index). cjxl copies a JXL's `jumb` and `jhgm`
into its output by itself: those copies are removed, so the new file holds
neither. The Explorer thumbnail box is made
again from the new file. A derivative (`--output-icc`, resize, sharpening)
takes no other box, with the same WARNING per box.

A derivative of an **animated** JXL is refused (an ERROR, no output): every
step of the recipe reads the first frame only.

The metadata is written as **plain** `Exif`/`xml ` boxes placed **before** the
codestream — the same layout the encoder produces. cjxl 0.12 would otherwise
leave them Brotli-compressed (`brob`) between the codestream parts, which
IrfanView cannot read (see *Viewer quirks* in the main README).

A re-encode or conversion of a source that carries **no** `jxlphoto-origin`
records where its first master came from: `jxlphoto-origin:jxl-lossy` or
`jxlphoto-origin:jxl-lossless` for a JXL no script of this toolkit wrote —
what `jxlinfo` reads in its header: `lossy` means XYB and certain loss, no
XYB means the last encode was lossless (the history before it is unknown) —
plain `jxl` when `jxlinfo` cannot tell, and in files written by v2.10.0.
`jxlphoto-origin:jpeg` is recorded when a `jbrd` container is converted (the
reconstructed JPEG is the master). An origin the source does
carry is kept, derivatives included, while verbatim copies (policy copies,
jbrd copies, the keep-smaller fallback) change no metadata and so gain none.
A source that carries other `jxlphoto-*` markers but no origin stays unknown —
never guessed.

Each re-encode also appends one `xmpMM:History` entry naming this toolkit's
version (`derived` for a derivative), keeping the entries the source carried;
the verbatim copies above gain none, since their bytes are the source's. The
exact format is in [Processing history (`xmpMM:History`)](README_jxl_tiff_encoder.md#processing-history-xmpmmhistory).

The `gen=` token at the head of the chain is **derived, never incremented**:
every write recounts the lossy (`d>0`) entries and keeps
`max(stored gen, count)`, so a hand-edited field self-corrects on the next
pass and the guard never undercounts. Any user text in the field (a caption)
stays first. Verbatim-copy paths (policy copies, jbrd copies, the
keep-smaller fallback) carry the field over byte-for-byte — no re-encode
happened, so nothing is recomputed.

The new record always goes to the output's xmpMM:History entry.
`--encode-tag` adds a visible copy: `history` (default: none; `xmp` is its old
name), `comment` (Explorer's Comments), `title` (dc:Description, the Title —
the only place up to v2.23.x) or `software` (EXIF Software field); `off`
records nothing — any previous record, `gen=` and chain together, is
**stripped**, and the History entry says `no encode record`, so a later run
never trusts stale parameters; it is the only way to deliberately discard
the lineage.

When a file carries the record in the OTHER field (it was written with a
different `--encode-tag`), the chain is **migrated**, never dropped, and the
generation count is read over both fields. Repeated entries are real history
(`cjxl d=0.1 e=7 | cjxl d=0.1 e=7` is two generations — a decode and a
re-encode at the same settings) and are never collapsed. Only when both
fields hold the same chain (or one extends the other) is it treated as one
history; otherwise both are kept, `dc:Description` first.

### Explorer thumbnails

A re-encoded output never inherits the source's thumbnail box (the metadata
copy does not carry it, and it would show the source's pixels). With
`EXPLORER_THUMBNAIL` / `--explorer-thumbnail` a fresh one is made from the
output — by default (`auto`) for every output when jxl-thumb is installed,
lossless outputs (`--distance 0`) only otherwise; `on` = every output, `off` =
none. It is added after the keep-smaller decision, so its ~90 KB never
decides whether a re-encode is kept. Verbatim copies keep the source's, which
is still valid (same image data). What it is and why lossless files need it:
[Explorer thumbnails in the encoder README](README_jxl_tiff_encoder.md#explorer-thumbnails-explorer_thumbnail---explorer-thumbnail).

### Explorer thumbnails for existing files (`--refresh-explorer-thumbnails`)

```
py jxl_recompressor.py "F:\Photos" --mode 8 --refresh-explorer-thumbnails
py jxl_recompressor.py "F:\Photos" --mode 8 --refresh-explorer-thumbnails --explorer-thumbnail on
py jxl_recompressor.py "F:\Photos" --mode 8 --refresh-explorer-thumbnails --explorer-thumbnail off
```

Re-encodes nothing. Takes the JXLs the given `--mode` would take as sources
(mode 0 = the folder, 8 = with subfolders, 6/7 = inside the export marker)
and, per `EXPLORER_THUMBNAIL`, stores the thumbnail of each one that has
none, renews a stale one (its fingerprint names other image data), leaves a
current one alone — or, with `off`, removes them. `auto` covers every file
when jxl-thumb is installed, and otherwise asks `jxlinfo` which files are
lossless. Small files are skipped (see the encoder's
*Explorer thumbnails*: an image no larger than the thumbnail, or a thumbnail
over 10% of the file).

It also **puts the EXIF back where IrfanView reads it.** Files written by
v2.17.0 to v2.19.0 have their EXIF stored after the XMP, and IrfanView then
shows no EXIF at all. The refresh moves the EXIF block before the XMP in
every file that needs it, whatever `EXPLORER_THUMBNAIL` says, and logs
`REORDERED` for a file where only that changed. Nothing else in the file
moves.

It also **puts a thumbnail back before the image data**, its documented
place. `--restamp-moved` and the `--provenance adopt` stamp of the encoder
moved an existing thumbnail box to the end of the file (fixed now). jxl-thumb
reads every box, so Explorer kept showing it; the refresh moves such a box
back, its bytes unchanged, and logs `REORDERED`.

Each file is edited through a copy beside it: the thumbnail box rewritten,
the integrity check, and the **whole image data compared byte for byte**
(SHA-256) before the copy replaces the file. The file then gets its **own
modified date back**: the encoder's sync compares that date with the TIFF's,
so a TIFF re-exported since still reads as newer and is reconverted on the
next sync. JPEG → JXL lossless files (`jbrd`) are never edited. A bare
codestream file (no container) is wrapped in one first; the image data is
unchanged. `--dry-run` lists what would change. It cannot be combined with
an output folder, `--delete-source` or the derivative options. Menu 6
of `jxl_photo.py` runs it.

## Output modes

Same semantics as the other scripts in the toolkit:

| Mode | What it does |
|---|---|
| 0 | Flat: file→file/folder. **Without an output argument — or with the source's own folder as output (what a manifest row sends; also under another name: a junction, a subst drive, a UNC share) — replaces the source in place** (confirmation required) |
| 1 | Flat folder → `recompressed_jxl/` subfolder inside it |
| 2 | Flat folder → explicit output folder (default: `<input>/recompressed_jxl`) |
| 3 | Recursive → mirror tree, `JXL_recompressed/` inside each source folder |
| 4 | Recursive → folder token replace (`16B_JXL` → `16B_JXL_small`; `_JXL_small` appended if no token) |
| 5 | Recursive → sibling `JXL_recompressed/` next to each source folder |
| 6 | Capture One `_EXPORT` workflow: files under marker folders → `<_EXPORT>/16B_JXL_small/` (folder name configurable with `--export-jxl-folder`) |
| 7 | Mode 6 restricted to one export subfolder (`--export-subfolder`) |
| 8 | Recursive **in place**: each JXL is replaced next to itself (confirmation required) |

Recursive scans skip this tool's **own output folders** below the input root
(`recompressed_jxl`, `JXL_recompressed`, `16B_JXL_small`, `JXL_small`) — plus
the modes 6/7 output folder configured via `EXPORT_JXL_FOLDER` /
`--export-jxl-folder` (e.g. a derivative folder such as `16B_JXL_sRGB`), so a
re-run never eats its own output. Pointing the input **at** such a folder to
compress it again is legitimate and works — only descendants are filtered.
Modes 6/7 also skip the transcoder's JPEG archives below the marker
(`JXL_jpeg` and its configured folders, read from its settings): they share
the masters' names and would land on the same output. A folder the encoder
writes masters into is never skipped (`16B_JXL`, `converted_jxl`,
`JXL_16bits` and their configured names — `converted_jxl` is the
transcoder's name too), nor a folder mode 7 asks for.

**Derivatives are left out** in mode 6, and in mode 7 without an explicit
subfolder: a file carrying `jxlphoto-derived` (a colour-converted, resized or
sharpened copy written by the recompressor or the transcoder) sits next to
its master with the same name and would land on the same output, so the run
used to stop on the duplicate — even when its folder was named only on a
command line (`--export-jxl-folder 16B_JXL_sRGB`). A file whose marker
cannot be read is kept. To process a derivative folder on purpose, use mode
7 with that folder as the subfolder.

**Which `_EXPORT` counts.** The first folder matching the marker **at or
below the input folder**; only when there is none below it, the closest one
above (a run pointed at a folder inside `_EXPORT`). A library stored under a
folder whose name also matches the marker (`Lightroom_Export`, `C1_Export`)
no longer anchors there instead of on the real `_EXPORT` below. A run
pointed AT such a folder still anchors on it (the input folder counts):
point it at the year or event folder inside.

Mode 2 is recursive and writes **flat by name**: an output folder that
equals the input folder is refused at startup (exit 2) — root files would be
replaced in place while files from subfolders were flattened into the root,
mixed with the originals they came from. Use mode 0 (flat) or 8 (recursive)
for a true in-place run. Mode 0 accepts its own folder as output: it is flat,
so that simply IS the in-place run. Modes 1/3/4/5/6/7 compute their own
folders and ignore the output positional. An output folder INSIDE the input
tree is scanned too: since 2.31.1-dev7 a run where one file's output would be
another file this run takes as a source — even one the policy skips
(`--on-unknown skip`) — stops before writing anything (exit 2, `Output would
overwrite another source of this run`), like two sources on one output. The
folders the other modes create themselves are skipped by name and are not
concerned.

Since 2.31.1-dev11 a second run over the same folders works again when the
marks prove it: a file in the inner folder whose `jxlphoto-src` (or, with
`--provenance content`, `jxlphoto-srcsum`) is the master's, and whose encode
record is the master's record plus a later encode — or the same record and the
same `srcsum` (a verbatim copy, keep-smaller or the "copy" policy) — is the
output of that master: it is not taken as a source (an INFO line counts
them). The marks are read only when such a pair exists. It is all or nothing:
with one file the marks do not prove, no file is taken out and the run is
judged as before (exit 2 whenever a master would write there), the log naming
each such file and why: a file without
marks (a jbrd archive, another program's JXL), marks that cannot be read, a
record that is not this master's plus a later encode (another master of the
same TIFF, a master re-made at another distance or effort, outputs made with
`--encode-tag off`). A derivative (`--output-icc`, resize, sharpening) in that
layout still ends with exit 2 from the second run on (it carries no
`jxlphoto-src`); `--no-overwrite-guard` changes nothing here, and the wizard
still treats the layout as in place. The simplest layout stays an output
folder outside the input, or one named like the script's own
(`recompressed_jxl`, `JXL_recompressed`, `JXL_small`, `16B_JXL_small` or the
names set in its settings), which the scan leaves out.

**Overwriting a foreign output is refused, in every mode.** A sync/`--overwrite`
run that would re-encode over an existing output whose
`jxlphoto-src:`/`jxlphoto-srcsum:` markers name a DIFFERENT origin refuses it
(`REFUSED | ... different origin`, exit 1, listed in the failures; previewed
by `--dry-run`), with or without `--delete-source`. Until the 2026-10-08 audit
this was only a warning, and only in modes 1/3 — but that output may be the
only copy of another photo whose TIFF an earlier encoder run deleted, and a
plain scheduled sync overwrote it (in the collapsing modes, with no warning
at all). A markerless or unreadable output keeps the old behaviour (it is
overwritten): there is nothing to compare. `--overwrite` does not override the
refusal — rename one of the files or write into another folder (moved
sources: `--provenance content`).

A lossless JPEG archive (jbrd) never carries markers, so it has its own rule
(#558): an existing jbrd output is overwritten only by the same bytes, or by an
archive that `djxl --reconstruct_jpeg` turns into the same JPEG (that photo
archived again at another effort). Anything else is refused — another JPEG's
archive, or a file that is no JPEG archive at all — with
`--no-overwrite-guard` too: the verbatim copy may be the only one left once
`--delete-source` removed its source.

## Deleting the originals

`--delete-source` removes each source JXL — unless the JXL changed on disk
since this run read it, or its output changed since this run wrote it (it is
then KEPT; both are asked again right before the delete, and for a
multi-page document for every page before the first is deleted) — after its
output is:

1. written and verified at its **final** path (container box-chain walk), and
2. for verbatim copies, **MD5-matched** against the source, and
3. matched to its source by provenance in the folder-collapsing modes
   (`--provenance path|content` via the `jxlphoto-src:`/`jxlphoto-srcsum:`
   markers).

4. decoded and compared with its source, pixel by pixel — pixel-exact for
   lossless→lossless, brightness/PSNR sanity floors when a lossy step is
   involved (`VERIFY_LOSSY_MIN_MEAN_RATIO`, `VERIFY_LOSSY_MIN_PSNR`).

That last check is `VERIFY_ROUNDTRIP` (on since 2.31.1-dev6, as in the
encoder): it runs in every run that deletes its sources and for every file
replaced in place (mode 8, mode 0 without an output folder) — a re-encode
that does not compare is an error, and its source stays. A plain copy to
another folder without a delete is not checked; `--verify-roundtrip` checks
every re-encode of the run. A derivative is never checked (it is not a
copy). It needs djxl, numpy and imagecodecs: a run that checks exits 2 before
any file without them. The check of an output that was already there
(`--delete-skipped`) runs in the delete gate, in parallel since 2.31.1-dev7
(the run's worker count, capped by memory): ten 45 MP masters already
recompressed take 12.4 s instead of 20.3 s with 16 workers. A check that
raises keeps its own source only; after a Ctrl+C no new check starts.

If the group markers of the run cannot be read (an ExifTool failure),
NOTHING is deleted and the run ends with exit 1. `--delete-skipped` widens the deletion to sources
whose output already existed (finishing an interrupted archive). The existing
output must pass every gate — and for a skipped **re-encode** that includes the
provenance proof, in **every** mode: its `jxlphoto-src`/`jxlphoto-srcsum`
markers must match the source's — the `srcsum` included, so the output of an
older master is never the proof for a master rebuilt since from a changed
TIFF (`KEEP (existing output was made from an EARLIER version of this
master …)`; re-run with `--overwrite`). The folder-preserving modes (1/3) used to
delete on the structural check alone, so a valid, newer, same-named output
written by a different photo could destroy the only copy of the source. The
recompressor copies the markers verbatim from the source, so a genuine previous
re-encode passes for free; a missing or unreadable marker fails **CLOSED** and
the source is KEPT (`KEEP (existing output carries no matching provenance
marker)`). Armed **without** `--delete-source` it does nothing (with a
warning): it used to delete already-archived sources with no confirmation and
no provenance check, and a same-named output from a different photo was enough
to destroy the only copy of a source.

Multi-page documents delete as a **group**: every page sharing a
`jxlphoto-mpg:` id in the same folder must pass its own gates, otherwise no
page of the group is deleted — a half-deleted group would be spread across
two folders with a dangling master page. A page that did not make it this run
at all (its conversion failed, a policy skipped it, provenance refused it)
counts as a failed page: it keeps its siblings too. So does a page that is
not in the run at all: each page records how many the split produced
(`jxlphoto-pages:`), and a group with fewer pages in the run than that — a
single file given as input, a sibling left out — is kept whole.

In-place runs (mode 0/8, and staging promotions) replace the source only
after the re-encode passed every gate (its pixel check included, see above), via a temp file in the destination
folder and a same-volume atomic `os.replace` — a cross-volume move failure
can no longer leave the original destroyed with the only good copy stranded
in staging under a UUID name. The source must also still be the file the run
read: one rewritten by another program during its re-encode is not replaced
(`REPLACE REFUSED, source kept`, counted as an error; the next run re-encodes
the new version). Multi-page documents replaced in place are
held together as well: pages of one `jxlphoto-mpg:` id are swapped only
after every page of the group has settled, and a page that failed, one
rewritten during the run, or one whose siblings did not all take part this
run vetoes the replacement of
the whole group (`GROUP HELD IN PLACE`, the re-encodes discarded). The
all-or-nothing rule the delete gate applies to deletion therefore extends
to the replacement itself, and no document is ever left spread across two
generations. When the group markers of some files cannot be read (an
ExifTool failure, an XMP it cannot parse), those files are not replaced, and
neither is any page of a multi-page group in their folders whose declared
page count (`jxlphoto-pages`) is not the number of its pages read — each is an
error, left as it is, and the next run tries again; the line names the files
(since 2.31.1-dev11: before, one such file held every in-place file of the
run). A file of that folder read without a group marker, and a group whose
pages are all there and read, are replaced. A read that names no file holds
every in-place file, as before. A page whose re-encode is no smaller than the original
(keep-smaller) holds its group the same way, and the line says so: such a
group is re-encoded, and held, on every run — `--no-keep-smaller` replaces
it whole.

Three interactive confirmations guard the deletion unless
`--delete-confirm-off` is passed — the wrapper (`jxl_photo.py`) charges its
own confirmation and passes this flag so the child never prompts on an
invisible stdin.

## Derivatives: colour conversion, resize and sharpening

A **derivative** is any run that shapes output pixels instead of plainly
recompressing the master: `--output-icc` (colour conversion), `--resize-long/-short/-percent`
(Lanczos resize) and/or `--sharpen` (output sharpening). The recipes combine,
and every guarantee below applies to all of them.

A derivative is made of the photo, never of the **thumbnail page** a split
TIFF carried (`<name>_page1_thumbnail.jxl`, marked `jxlphoto-thumb`): those are
skipped and counted in one line (since v2.18.0; v2.17.0 wrote a 160×120
derivative of each). A plain recompression still includes them, so a split
stays complete. The same goes for the 160 px thumbnail a camera or its
software writes into its own TIFF without flagging it (NX Studio, Fuji Hyper
Utility; archived as `<name>_page1.jxl`): a page other than the first that is
at most 160 px on its long side gets no derivative (v2.28.0). Nor does a
scanner's **infrared (mask) page** — SilverFast writes the IR of a scan as a
page of its own, archived with `jxlphoto-subfiletype:4` (since v2.31.0-rc7:
each delivery folder used to get a grey "photo" of the infrared, and the
transcoder's JPEG/PNG copies the same).

`--output-icc sRGB|AdobeRGB|<path to .icc>` converts the master: it is decoded
at 16 bits, converted from its own profile (fixed **relative
colorimetric + black point compensation**) and re-encoded at the requested
`--distance` — still **16 bits** (8-bit lossy JXL was measured to be no
smaller, so there is no 8-bit option). Plain matrix/shaper profiles (a 3×3
matrix with gamma or sRGB-form curves: sRGB, AdobeRGB, ProPhoto and the other
working spaces) are converted in Python, without a temporary PNG; any other
profile, a resize or a sharpening goes through ImageMagick
(`FAST_COLOR_CONVERSION`, below). Use it to make light delivery copies
from the masters, e.g. a ~4 MB sRGB file to replace a JPEG:

```
Capture One  ->  _EXPORT/TIFF16/*.tif   (16-bit ProPhoto)

# master (as usual)
py jxl_tiff_encoder.py "F:\Fotos\2025" --mode 7 --export-subfolder TIFF16 --distance 0.05
    ->  _EXPORT/16B_JXL/*.jxl

# light 16-bit sRGB derivative (replaces the JPEG), profile swapped in the name
py jxl_recompressor.py "F:\Fotos\2025" --mode 7 --export-subfolder 16B_JXL `
     --export-jxl-folder 16B_JXL_sRGB --output-icc sRGB --distance 1.0 --sync `
     --rename-from ProPhoto-g22 --rename-to sRGB
    ->  _EXPORT/16B_JXL_sRGB/_DSC0013_sRGB_v1.jxl

# light JXL derivative, 4000 px on the long edge, with screen sharpening
py jxl_recompressor.py "<pasta>" --mode 7 --export-subfolder 16B_JXL `
     --export-jxl-folder 16B_JXL_4k --output-icc sRGB --resize-long 4000 `
     --sharpen screen --distance 1.0
```

| Target | What it is |
|---|---|
| `sRGB` | built-in sRGB (Pillow/LittleCMS); needs Pillow |
| `AdobeRGB` (also `adobe`, `adobergb1998`) | built-in Adobe RGB (1998)-compatible matrix/TRC profile (verified: 0 difference from Adobe's own profile in 8 bits at intents 0 and 1, and cjxl records D65 / 0.64, 0.33 · 0.21, 0.71 · 0.15, 0.06) |
| any path to `.icc`/`.icm` | a real **RGB** profile; CMYK/grey files are refused before the batch starts |

The derivative is built **from the master JXL**, not from the TIFF: measured
on a 16 MP ProPhoto photo, master d=0.05 → sRGB d=1.0 gave 38.086 dB against a
direct encode of the TIFF at 38.102 dB — a 0.017 dB difference, at the same
size. "Keep the original colour space" is simply not passing `--output-icc`.

Guarantees, all fail-closed:

- **Never in place.** Modes 8 and 0-without-output are refused (exit 2): the
  converted file would replace the master. Pick a mode that writes to another
  folder (1–7).
- **Never deletes.** `--delete-source`/`--delete-skipped` with a derivative are
  refused (exit 2), and `--verify-roundtrip` too (it compares against the
  source, which a converted derivative no longer matches).
- **Never overwrites what is not its own derivative**, even with
  `--overwrite`: an existing file at the destination without a
  `jxlphoto-derived:` token (or whose markers cannot be read) is REFUSED, so
  pointing `--export-jxl-folder` at the master folder cannot destroy the
  masters.
- **Re-derives when the recipe changes.** Each output records
  `jxlphoto-derived:<recipe>` (`sRGB` / `AdobeRGB` / `icc-<md5[:12]>` / `keep`
  for no conversion, `grey` for a grey master a conversion was asked for —
  never converted, and never re-derived for it, since 2.31.1-dev10, plus `@long2048`/`@short1080`/`@pct50` (`+up` when an
  upscale was allowed) and `+screen`/`+print`), followed by the encode record
  `/d<distance>e<effort>` (e.g. `sRGB/d4e9`). A run with another recipe
  re-derives instead of trusting (and skipping) the old file. An identical
  re-run with `--sync` SKIPs normally.
  A distance below this cjxl's floor is recorded AS the floor (cjxl clamps it
  to the same output, so 0.01 and 0.05 are the same encode). With
  `REDERIVE_ON_ENCODE_CHANGE` (default True) a `--sync` run also re-derives
  when the recorded distance/effort differ from this run's — changing the
  preset's `--distance`/`--effort` refreshes existing derivatives. Labels
  written before v2.7.0 carry no encode record and are NEVER re-derived for
  distance/effort (the run logs how many it saw and suggests one
  `--overwrite` pass to refresh them); use
  `--no-rederive-on-encode-change` to apply a new distance/effort to new files
  only.
  **Only an upgrade re-derives at the same distance.** At one distance cjxl
  aims at the same quality, and a higher effort only buys a smaller file. So a
  run that asks for a LOWER effort than the derivative records keeps the
  existing file (re-encoding would cost CPU time and return a larger one), and
  a higher effort re-derives it. A distance change re-derives in either
  direction. The run logs how many it kept this way;
  `REDERIVE_ON_LOWER_EFFORT = True` or `--rederive-on-lower-effort` re-derives
  on any change instead.
  A streamed encode is marked with an `s` (`sRGB/d3e9s`): cjxl 0.12 streams by
  default below effort 7, at effort 7 under distance 3 and at effort 8-9 up to
  distance 0.5, and always with `--buffering 1`-`3`. A streamed effort 8-9
  encode is effort 7's file (see "Streaming vs whole-image" below), so the
  ranking is e7 streamed = e8/e9 streamed < e7 whole-image < e8 < e9. In
  practice: derivatives made with `--buffering 1` at e9 are re-derived by a
  whole-image e9 run, and switching from e9 to e7 keeps them. A record without
  the `s` reads as whole-image — including labels written before the mark
  existed, even when that encode was really streamed: refresh those with one
  `--overwrite` pass.
- **Removes the archive provenance**: `jxlphoto-src:`/`jxlphoto-srcsum:` are
  dropped (a derivative must never prove the original TIFF is archived — the
  encoder would otherwise accept it under `--delete-skipped`), and the
  `jxlphoto-iccprofile` copy is replaced by the target profile, so
  decoding the derivative to TIFF labels it with the colour space its pixels
  are really in.
- `copy` policies (downgrade/regeneration/jbrd) become **skip** and
  keep-smaller is turned **off**: a verbatim copy would carry the source
  colour space into a folder that promises the target's.

Costs and notes:

- Memory: see [Memory and --workers](#memory-and---workers) — the worker count
  is capped automatically. The intermediates live in `TEMP_DIR` and are
  removed per file.
- A derivative needs `djxl` and `magick` on PATH, plus Pillow (even for
  AdobeRGB: the sRGB profile assigned to sources that decode without one comes
  from Pillow).
- The usual classification still applies: a derivative at the **same**
  distance as the master (master d=0.05 → sRGB d=0.05) reads as a
  "downgrade" and the default policy would skip it — pass
  `--on-downgrade convert` for that.
  The run ends with a warning saying how many files got no derivative this
  way (since v2.15.2), so a folder left empty does not read as up to date.
- To decode only the masters to TIFF later, use the decoder in mode 7 with
  `--export-subfolder 16B_JXL`. The decoder's mode 6 skips the derivative
  folder named in this script's settings (`EXPORT_JXL_FOLDER`), but not one
  named only on the command line, like `16B_JXL_sRGB` here.

### Resize and sharpening

`--resize-long PX`, `--resize-short PX` and `--resize-percent P` (mutually
exclusive) write the derivative at another size; the aspect ratio is always
kept. Without `--allow-upscale` an image already smaller than the target is
**never enlarged** — it keeps its size and the run logs
`Already smaller than the target — kept at W×H`; `--resize-percent` above 100
is an error without the flag, and when an upscale is allowed the label records
it (`+up`).

`--sharpen none|screen|print` (default `none`) applies output sharpening after
the resize. Colour images are sharpened on the Lab **L** channel only (no
colour fringes); a grey image is sharpened directly. The preset numbers live
in one table (`SHARPEN_PRESETS`), in **output pixels** so one preset works at
any size, calibrated against Capture One:

| Preset | sigma (px) | gain | threshold |
|---|---|---|---|
| `screen` | 0.80 | 0.60 | 0 |
| `print` | 3.24 | 0.77 | 0 |

Calibrated 2026-09-25/26 against Capture One's **default** "screen" and "print"
output-sharpening presets: the same 4 photos (Nikon Z7, 16-bit) exported with
sharpening off, screen and print at 1000, 2000 and 3000 px long edge and at full
resolution (8256 px), and a grid search of this operation on the "off" export.
Capture One keeps the **radius** nearly constant in output pixels (print ≈ 3 px
at every size); only the screen **amount** falls as the image grows. So:

| Preset | Distance from Capture One's per-size best (1000 / 2000 / 3000 / 8256 px) |
|---|---|
| `print` 3.24 · 0.77 | ≤ 0.1 dB at every size (visually the same halos) |
| `screen` 0.80 · 0.60 | −1.3 / −0.7 / −0.2 / −1.6 dB — the best single value |

The `--sharpen-sigma`/`--sharpen-gain`/
`--sharpen-threshold` expert overrides are deliberately **outside** the recipe
label: after changing one, re-derive with `--overwrite` (the sync would
otherwise see the old label as current). Without `--sharpen screen|print` they
are inert (a warning is printed). The Lanczos resize runs in the image's own
gamma-encoded space (the ImageMagick default), not in linear light.

Resize and sharpening work with or without `--output-icc`: without it the
source colour space is kept — the source profile is assigned explicitly before
the shaping pass and re-assigned after the Lab sharpening drops it, so the
output's ICC copy still describes its pixels. A greyscale image is
never colour-converted (an RGB profile on a single channel is invalid), but it
is still resized and sharpened.

## Renaming the outputs (`--rename-from` / `--rename-to`)

`--rename-from TEXT --rename-to TEXT` swaps a piece of the output **file name**
at planning time — the semantics are exactly the transcoder's: literal,
case-sensitive, only the **first** occurrence, only in the stem (the extension
never changes). A name without the token is kept, with a warning naming how
many files were left alone. The rename applies to any run, with or without
`--output-icc` — this is how the profile in the name follows the derivative:

```
py jxl_recompressor.py "F:\Fotos\2025" --mode 7 --export-subfolder 16B_JXL `
     --export-jxl-folder 16B_JXL_sRGB --output-icc sRGB --distance 1.0 --sync `
     --rename-from ProPhoto-g22 --rename-to sRGB
    master:    _EXPORT/16B_JXL/_DSC0013_ProPhoto-g22_v1.jxl
    derivative: _EXPORT/16B_JXL_sRGB/_DSC0013_sRGB_v1.jxl
```

The name is changed **before** the run plans, so the sync finds the renamed
output on the next run, the non-derivative refusal and the duplicate-output
abort see the real destination, and two sources collapsing onto one renamed
name abort the run (exit 2) instead of overwriting each other.

In-place runs (mode 8, or mode 0 without an output folder) are **refused**
(exit 2): a renamed "replacement" is a new file beside its source, which the
next recursive scan would pick up as a fresh input while the source is never
replaced.

## Memory and --workers

Most re-encodes **stream**: `cjxl` holds a little more than one row of blocks at
a time, so the worker count is limited by CPU, not memory. Four settings make it
encode the **whole image at once**, and then each worker's peak jumps 2.5–8×:

- **effort ≥ 10**, any distance;
- **effort 8–9** and **distance > 0.5**;
- **effort 7** and **distance ≥ 3**;
- **`--buffering 0`** (any effort).

Everything else streams. Measured on 45 MP 16-bit photos, libjxl 0.12.0:

| Encode | Peak per worker |
|---|---|
| streaming (the common case) | ~1.5 GB |
| whole image, effort 7 | ~3.6 GB |
| whole image, effort 8+ | ~12.4 GB |

**The 2026-10-04 incident.** The scheduled MOBILE preset recompressed 45 MP
photos at **d=3, effort 7** with `--workers 30` — the whole-image path. 30 ×
3.6 GB ≈ **107 GB**, far above the 76.6 GB commit limit of the 64 GB machine
it ran on: 314 of 681
files failed with `JxlEncoderProcessOutput failed` / `WinError 1455`, and one
worker hung forever when the MemoryError landed in a subprocess reader thread.

**The run caps the encodes for you.** Before the pool starts it takes the
**largest** file in the batch and estimates the peak of one cjxl from the
distance, effort and buffering. At most as many cjxl as fit in the memory
budget times `WORKER_MEMORY_FRACTION` (1.0; the estimate already sits ~10 %
above the measured peak) run at once. The other steps of
a file — the djxl decode, the colour/resize/sharpen recipe, exiftool, the
checks — need far less (~1.8 GB at 45 MP), so the memory left over pays for
**extra workers that prepare the next files** while the encodes run: a cjxl
slot no longer sits idle while its worker decodes. The whole run (every
slot at its cjxl peak plus every extra worker at its side-step peak) stays
within the budget.
It logs `Memory: ~N GB per cjxl (...), ~M GB per file being prepared | B GB
available (commit|physical) | workers W, cjxl at a time S` and warns
`--workers N reduced to W` with the `--buffering 1` remedy on the
whole-image path. When nothing is left over after the slots there are no
extra workers (W = S), exactly as before; `--verify-roundtrip` never adds
them. The startup `Mode: ... | workers:` line still shows what you asked
for.

The budget (`WORKER_MEMORY_LIMIT`, default `"both"`) is the **smaller** of two
readings taken when the run starts:

- **commit** — what the system can still commit (RAM + pagefile). The hard
  limit: past it cjxl fails with WinError 1455. Programs left open shrink it by
  more than the RAM they use (a raw editor can hold 15 GB of commit while using
  3 GB of RAM; a browser with many tabs, ~10 GB for ~5 GB). With a small
  pagefile this is the one that decides.
- **physical** — physical RAM still available (free + standby cache). With a
  large pagefile the commit limit alone would allow more workers than the RAM
  holds, and the run would page to disk.

`"commit"` or `"physical"` uses only that reading. Measured on the 64 GB
machine (2026-10-07, cjxl 0.12, 45 MP at d=3 e=9: **11.8 GiB of commit per
cjxl**, estimated 13.4): with the automatic 13.7 GB pagefile and a desktop
open, ~32 GB could still be committed while ~39 GB of RAM was free — 2
workers at the fraction of the time (0.8). A fixed 32 GB pagefile raises the commit budget to ~51 GB, so RAM
decides and the same run gets 3. Closing other programs — or `--buffering 1` —
also gives workers back.

Measured during a real MOBILE run (2026-10-09, 45 MP at d=3 e=9, 3
workers before this change): each cjxl peaked at **12.1 GiB** but averaged
8.6 GiB, and used about **one CPU core**. Because every worker also spent
about a third of its time decoding and converting, only ~2.2 of the 3
encodes were running on average and ~30–40 GB of RAM stayed free. With the
extra workers the slots stay busy: at the default 1.0 the same run gets 3
encodes + 3 workers preparing (at 1.1, 4 + 2 — tighter: it counts on the
estimate's margin).

**If files still fail for lack of memory**, the summary says so:
`N error(s) look like the system ran out of memory — lower --workers or
WORKER_MEMORY_FRACTION, or use --buffering 1`. The failed files have no output,
so the next run retries them.

**More than ~8 workers buy almost nothing.** Measured throughput (24 files,
JXL → d=3 e=7):

| Workers | 1 | 4 | 8 | 8 + `--buffering 1` | 16 + `--buffering 1` |
|---|---|---|---|---|---|
| files/s | 0.23 | 0.50 | 0.61 | 0.68 | 0.73 |

`--buffering 1` (or 2/3) forces the streaming path at any distance/effort. What
that costs depends on the effort — measured below.

### Streaming vs whole-image: what `--buffering 1` costs (measured)

**Tested with cjxl v0.12.0** (`4128790`, AVX2, Windows 11, 32 threads, 64 GB).
cjxl's choice between the two paths is libjxl's own rule
([`CanDoStreamingEncoding`](https://github.com/libjxl/libjxl/blob/v0.12.0/lib/jxl/enc_frame.cc))
and may change in another version — re-measure with
`tools/buffering_benchmark.py` after an upgrade.

Four real photos (three 45.4 MP Nikon Z8, one 24.4 MP), converted from the
16-bit ProPhoto TIFF masters to 16-bit sRGB PNG — the input of an sRGB
derivative. Each encoded at distance 3 with cjxl's default and with
`--buffering 1`, then compared with the reference by
[SSIMULACRA2](https://github.com/cloudinary/ssimulacra2) (higher is better;
~70 is "high quality") and Butteraugli (lower is better).

**Effort 7, d = 3** (the default is whole-image from d = 3 up):

| | default (whole image) | `--buffering 1` (streaming) |
|---|---|---|
| File size | — | **+1.2 to +2.0 %** |
| SSIMULACRA2 | — | −0.001 to +0.016 (no difference) |
| Butteraugli max / 3-norm | — | identical |
| Peak memory per file (45 MP) | 2.9–3.1 GB | ~1.0 GB |
| Time per file | ~4 s | ~4 s |

At effort 7 the two paths produce **the same image**; whole-image only packs it
~1.5 % tighter. Below d = 3 effort 7 already streams (d = 2.5 gave byte-identical
files either way).

**Effort 9, d = 3** (the default is whole-image above d = 0.5):

| | default (whole image) | `--buffering 1` (streaming) |
|---|---|---|
| File size | — | **+7.2 to +10.3 %** |
| SSIMULACRA2 at the same distance | — | +0.4 to +2.2 |
| Peak memory per file (45 MP) | **11.4–11.8 GB** | ~1.0 GB |
| Time per file (wall / CPU) | 60–67 s / 124 s | 6 s / 40 s |

And the decisive row: **effort 9 with `--buffering 1` gives effort 7's file** —
identical SSIMULACRA2 and Butteraugli to three decimals, sizes within 0.3 %. In
streaming mode the extra effort-9 work does not happen. Whole-image effort 9 is
a genuinely different encode: smaller and a little softer at the same distance.
**At the same file size** (interpolated on the effort-7 curve, d = 3 to 3.5) it
scores +0.05 to +1.1 SSIMULACRA2 above effort 7 — real but small, for 3× the CPU
and 11× the memory.

**Recommendations**

- **Effort 7** is the sensible batch setting. At d ≥ 3, `--buffering 1` costs
  ~1.5 % in size and nothing measurable in quality — use it whenever the memory
  cap lowers your workers.
- **Effort 8–9 only on the whole-image path**: ~8 % smaller files and a slightly
  better quality-per-byte, at ~3× the CPU and ~11.5 GB per 45 MP worker (the
  run will cap `--workers` to fit).
- **Never combine effort 8–9 with `--buffering 1`**: you get effort 7's result
  and pay a little more time for it. Choose effort 7 instead.
- Masters (d ≤ 0.5) are not affected: there effort 8–9 streams by default.

## All flags

```
py jxl_recompressor.py <input> [output] [flags]

input / output        Input JXL file or folder / optional output (modes 0 and 2;
                      other modes warn that the output positional is ignored)
--version             Print the toolkit version and exit
--mode 0-8            Output folder mode (default 0)
--workers N           Parallel workers (default: min(CPU, 16))
--overwrite           Always recompress, even if the output exists
--sync                Recompress only when the source JXL is newer than the output
--distance 0-25       Target JXL distance (default: CJXL_DISTANCE = 1.0)
--effort 1-10         cjxl effort (default: CJXL_EFFORT = 7)
--buffering 0-3       [libjxl >= 0.12] encoder buffering level
--on-downgrade POL    ask/copy/skip/convert for requests that cannot gain (default: ask)
--on-regeneration POL ask/copy/skip/convert on a REPEATED lossy re-encode
                      (gen >= 2) and the request adds another (default: ask)
--on-unknown POL      ask/copy/skip/convert for files with no d=/e= record (default: convert)
--on-scan POL         ask/copy/skip/convert when a film scan would be re-encoded
                      lossy (default: copy; derivatives and lossless requests
                      are never affected)
--scan-scope all|raw  Which film scans --on-scan protects (default: all)
--jbrd-policy POL     copy/skip/convert for JPEG-recoverable JXLs (default: copy)
--no-keep-smaller     Keep the re-encoded file even when it is not smaller
--rederive-on-encode-change
--no-rederive-on-encode-change
                      Derivatives only: re-derive an existing output whose
                      recorded distance/effort differ from this run's
                      (--rederive-on-encode-change: default,
                      REDERIVE_ON_ENCODE_CHANGE = True), or only when the
                      colour/resize/sharpening recipe changes
                      (--no-rederive-on-encode-change). Ignored, with a
                      warning, on plain recompressions
--rederive-on-lower-effort
--no-rederive-on-lower-effort
                      Derivatives only, with re-derive on encode change on:
                      also re-derive when this run's effort is LOWER than
                      the recorded one at the same distance
                      (--rederive-on-lower-effort), or keep the existing,
                      better-encoded file (--no-rederive-on-lower-effort:
                      default, REDERIVE_ON_LOWER_EFFORT = False). Ignored,
                      with a warning, on plain recompressions
--output-icc TARGET   sRGB / AdobeRGB / path to an RGB .icc: write a
                      16-bit colour-converted derivative instead of a plain
                      recompression. Never in place, never with --delete-source.
                      See "Derivatives: colour conversion, resize and
                      sharpening" above
--resize-long PX      Output long edge in pixels (derivative; aspect kept).
--resize-short PX     Output short edge in pixels. Mutually exclusive with the
--resize-percent P    other two; P is a percentage. Without --allow-upscale the
                      image is never enlarged
--allow-upscale       Let --resize-long/-short/-percent enlarge an image smaller than the target
                      (recorded in the recipe as +up)
--sharpen MODE        none (default) / screen / print: output sharpening after
                      the resize (Lab L channel only)
--sharpen-sigma N     Expert overrides of the sharpening preset (px, gain,
--sharpen-gain N      0-1 threshold). Only with --sharpen screen|print; NOT in
--sharpen-threshold N the recipe label — re-derive with --overwrite after
                      changing one
--rename-from TEXT    Replace this text in each output file name (literal,
                      case-sensitive, first occurrence, extension untouched;
                      same semantics as the transcoder's flag)
--rename-to TEXT      Replacement for --rename-from (may be empty)
--encode-tag MODE     history/comment/title/xmp/software/off — a visible copy of the new d=/e= (always in xmpMM:History; default: history)
--delete-source       Delete each source JXL after its output is verified
--delete-skipped      Also delete sources whose output already existed
--verify-roundtrip    Decode and compare pixels of every re-encode (without it,
                      VERIFY_ROUNDTRIP checks those that delete or replace in place)
--delete-confirm-off  Skip the interactive delete confirmation (wrapper passes this)
--provenance MODE     path/content — how an existing output is matched to its source
--no-overwrite-guard  Overwrite an existing output whose markers name a DIFFERENT
                      origin anyway, with a log line per file (renamed folders,
                      sources never deleted). Refused with --delete-source (exit 2).
                      Still refused: the derivative own-output check. Same as
                      OVERWRITE_GUARD = False. See "Renamed folders and the
                      overwrite guard" in behavior_and_limitations.md
--staging DIR         Staging directory on a fast SSD (overrides TEMP2_DIR). A move
                      out of it to another drive is read back and compared
                      (VERIFY_STAGING_COPY; always in a run that deletes). A
                      staging folder or TEMP_DIR inside the input folder is
                      refused (exit 2)
--clean-staging       Sweep staging leftovers older than 1h before the run, by
                      their newest date (creation included) and only names
                      with a uuid4 prefix (nothing while another run uses the
                      same staging folder). A leftover temp beside an output
                      is removed by a run that writes it only once that old
--no-preflight        Skip the advisory free-space check (it counts only the
                      files this run writes: up-to-date outputs in a sync
                      and policy skips are left out)
--export-marker NAME  Marker folder name for modes 6/7 (default: _EXPORT)
--export-subfolder N  Mode 7: only files under EXPORT_MARKER/<name>
--export-jxl-folder NAME
                      [Modes 6/7] Output folder under the marker (default:
                      EXPORT_JXL_FOLDER, '16B_JXL_small'). Must be one plain
                      folder name that is not the marker and not the input
                      subfolder. The configured folder is skipped as a source
                      by later recursive scans
--dry-run             Simulate: nothing written, copied, replaced or deleted
--explorer-thumbnail auto|on|off
                      Thumbnail stored in the outputs for jxl-thumb
                      (EXPLORER_THUMBNAIL): auto = every output when
                      jxl-thumb is installed, lossless only otherwise
                      (default); on = every output; off = none
--refresh-explorer-thumbnails
                      Re-encode nothing: store, renew or (with
                      --explorer-thumbnail off) remove the thumbnails of the
                      JXLs this --mode takes as sources, in place, each file
                      keeping its modified date. See "Explorer thumbnails for
                      existing files"
--summary-json        Machine-readable ##JXLSUM## line consumed by jxl_photo.py
                      (hidden from the help text; not a user-facing flag)
```

## Script settings overlay

The settings at the top of this script can also be changed without editing
it, in the JSON file the wrapper's script settings write (Settings, menu 9 → 2;
[details](README_jxl_tools.md#script-settings-menu-9-option-2)):

```json
{"jxl_recompressor": {"ON_DOWNGRADE": "skip", "WORKER_MEMORY_FRACTION": 0.8}}
```

Read when the script starts, from the path in `JXLPHOTO_SETTINGS` (set but
empty = off), else `.jxl_script_settings.json` next to the scripts, else the
same name in the user profile. Only the settings this script lists in
`_OVERLAY_SETTINGS` are taken, each checked against its type, range or
choices; the safety settings (deletion, confirmations, guards, verification
thresholds, `OVERWRITE`, `STRIP_METADATA`, `EMBED_ICC_IN_JXL`, and since
2.31.1-dev11 the guards against a lossy re-encode `ON_UNKNOWN`,
`ON_REGENERATION`, `JBRD_POLICY` and `KEEP_SMALLER`: set them here, at the top
of the script, or with their flags) never are. The log names the file
and every setting it changed (`Script settings overlay: <file>: N value(s):
...`) and every entry it refused. A flag on the command line still wins over
both.

---

## Settings

Same model as the other scripts: defaults live at the top of
`jxl_recompressor.py`, CLI flags override them per run.

```python
CJXL_DISTANCE = 1.0          # Target distance (0-25)
CJXL_EFFORT = 7              # Effort: size/encode-time, NOT quality
CJXL_BUFFERING = None        # [libjxl >= 0.12] --buffering for cjxl. None = cjxl
                             # chooses (streaming, EXCEPT the whole-image cases
                             # in "Memory and --workers"); 1-3 = always stream
WORKER_MEMORY_FRACTION = 1.0 # Share of the memory budget the run may take:
                             # caps how many cjxl run at once (and --workers);
                             # 0 disables the cap
WORKER_MEMORY_LIMIT = "both" # Budget of the cap: "both" (smaller of commit and
                             # physical RAM), "commit" or "physical"
OVERWRITE = "smart"          # False | "smart" (source newer) | True
ON_DOWNGRADE = "ask"         # ask/copy/skip/convert
ON_REGENERATION = "ask"      # ask/copy/skip/convert (gen >= 2 + lossy request)
ON_UNKNOWN = "convert"       # ask/copy/skip/convert
ON_SCAN = "copy"             # ask/copy/skip/convert (film scan + lossy request)
SCAN_SCOPE = "all"           # all / raw: which film scans ON_SCAN protects
SCANNER_SOFTWARE = (...)     # Software names that mark a film scan (same
                             # list as the encoder's)
JBRD_POLICY = "copy"         # copy/skip/convert
KEEP_SMALLER = True          # Verbatim copy when the re-encode is not smaller
FAST_COLOR_CONVERSION = True # --output-icc: plain matrix/shaper profiles are
                             # converted in Python (littleCMS's math, never
                             # more than 1 in 65535 from ImageMagick on real
                             # photos) and the image goes to cjxl in memory:
                             # no ImageMagick, no temporary PNG. Any other
                             # profile, a resize or a sharpening keeps
                             # ImageMagick. False = always ImageMagick
REDERIVE_ON_ENCODE_CHANGE = True
                             # Derivatives: a sync run re-derives when the
                             # recorded distance/effort differ (also
                             # --rederive-on-encode-change /
                             # --no-rederive-on-encode-change)
REDERIVE_ON_LOWER_EFFORT = False
                             # Derivatives: also re-derive when only the
                             # effort goes DOWN at the same distance (also
                             # --rederive-on-lower-effort /
                             # --no-rederive-on-lower-effort)
ENCODE_TAG_MODE = "history"  # history/comment/title/xmp/software/off
EXPLORER_THUMBNAIL = "auto"  # auto (every output with jxl-thumb installed,
                             # else lossless outputs) / on / off; also
                             # --explorer-thumbnail and
                             # --refresh-explorer-thumbnails
EXPLORER_THUMBNAIL_SIZE = 768  # long side in pixels
EXPLORER_THUMBNAIL_MAX_SHARE = 0.10
                             # none when the thumbnail would be more than this
                             # share of the file (small files decode fast)
CJXL_TIMEOUT = 900           # Per-file cjxl/djxl/magick timeout (seconds)
EXIFTOOL_TIMEOUT = CJXL_TIMEOUT
                             # Per-file exiftool calls (metadata copy, source
                             # profile read): same patience as the codec — a
                             # busy hard disk can stall them for minutes
EXIFTOOL_STAY_OPEN = True    # Windows: keep ExifTool open (-stay_open) and
                             # send it the per-file commands instead of
                             # starting it for each one (~0.2 s per start;
                             # one that copies XMP fields from a file still
                             # gets a process of its own);
                             # same answers, ended with the script (a Job
                             # Object). False = one ExifTool per command
EXIFTOOL_BATCH_STALL = 180   # Planning-time batch reads (up to 400 files per
                             # call): stopped after this long with no output
                             # from exiftool (a hang) …
EXIFTOOL_BATCH_TIMEOUT = 1800  # … or after this long in all; a slow disk that
                             # keeps printing is left to finish (#537)
VERIFY_ROUNDTRIP = True      # Pixel comparison before a delete or an in-place replace
VERIFY_STAGING_COPY = True   # Read a copy out of staging to another drive back (always when deleting)
DELETE_SOURCE = False        # Delete sources after verification
DELETE_SKIPPED = False       # Also delete already-archived sources
PROVENANCE_CHECK = "path"    # path | content
OVERWRITE_GUARD = True       # False = overwrite an output made from another
                             # source path (also --no-overwrite-guard); never
                             # with DELETE_SOURCE (that run exits 2)
DELETE_CONFIRM = True        # Interactive confirmations before deleting

RESIZE_MODE = None           # None | "long" | "short" | "percent" (--resize-long/-short/-percent)
RESIZE_VALUE = None          # px, or percent for RESIZE_MODE == "percent"
ALLOW_UPSCALE = False        # Let --resize-long/-short/-percent enlarge smaller images
SHARPEN = "none"             # none | screen | print (--sharpen)
SHARPEN_SIGMA = None         # Expert overrides, OUTSIDE the recipe label
SHARPEN_GAIN = None
SHARPEN_THRESHOLD = None

CONVERTED_JXL_FOLDER = "recompressed_jxl"   # mode 1/2 default
JXL_FOLDER_NAME = "JXL_recompressed"        # modes 3/5
JXL_SUFFIX_TO_REPLACE = "JXL"               # mode 4
JXL_SUFFIX_REPLACE = "JXL_small"            # mode 4
EXPORT_MARKER = "_EXPORT"                   # modes 6/7
EXPORT_JXL_FOLDER = "16B_JXL_small"         # modes 6/7
EXPORT_JXL_SUBFOLDER = ""                   # mode 7
```

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Done, no errors (skips are not errors) |
| 1 | One or more files failed / pre-flight refused the run / the delete gate refused the whole run (group markers unread: nothing deleted) |
| 2 | Usage error (argparse), the run aborted early (disk full), or a run that checks its pixels (`VERIFY_ROUNDTRIP`) without djxl/numpy/imagecodecs |
| 3 | Aborted by the user at the delete confirmation |
| 130 | Interrupted with Ctrl+C: no new file started after it and nothing was deleted, the files in progress finished — an in-place replacement in progress completed its swap —, the summary printed (a second Ctrl+C stops at once). Since 2.31.1-dev2 the codecs do not receive the Ctrl+C: the files in progress really finish. Ctrl+Break, or closing the window, still stops everything at once. |

A run that had errors names the failed files once more at its end
(`Errors (N):`, WARNING lines, the first ten), for whoever reads only the last
lines of a console or a log. Not with `--summary-json`: the wizard prints its
own list.

## Notes

- A **bare codestream** JXL (no container boxes) never passes the delete
  gate — every output of this toolkit is a container, so bare means
  something went wrong mid-write.
- In-place modes never "skip existing" — output **is** input; the
  keep-smaller check is what protects them.
- `--summary-json` is the contract `jxl_photo.py` parses after each child
  run; the human log goes to `Logs/jxl_recompressor/`.

## Version history

Feature and fix history: [version_history.md](./version_history.md) · [bug_tracking_since_v1.0.md](./bug_tracking_since_v1.0.md) · [new_features_since_v1.0.md](./new_features_since_v1.0.md)

## License

MIT License — feel free to use, modify, and distribute.

## Acknowledgments

- [libjxl](https://github.com/libjxl/libjxl) team for JPEG XL implementation
- [ExifTool](https://exiftool.org) by Phil Harvey for metadata handling
- [Claude](https://www.anthropic.com/claude) (Anthropic) and [DeepSeek](https://www.deepseek.com), among other AI tools, for code assistance, reviews and technical discussion

# What can be turned off, and the risk

← [JXL Photo](../README.md) · [All pages](README.md)

*A technical page, for looking something up. You don't need it to use JXL Photo: [the guide to the window](window.md) is enough.*

Which settings make a run faster, how much, and what each one risks. Every entry says what still protects your files afterwards. Where a cost was not measured, the page says so instead of guessing. The default of every setting named here is in [settings and options](settings.md).

## In three lines

1. If you use neither `--delete-source` nor an in-place replacement, you pay almost no checking at all.
2. In a run that deletes, the pixel check weighs most, and it is the only thing between a bad file and the loss of the original.
3. To save time, change the effort, the workers and where the staging folder lives, in that order.

How the small costs below were measured: 8 TIFFs of 24 MP (0.83 GB) or 10 JPEGs (70 MB), the settings file off, 8 workers, three alternating runs per variant. The encoder on 8 files alternates between about 6.7 s and 8 s with the same command, so a difference under 1 s over 8 files says nothing. Bigger libraries and slower disks were not measured, except where an entry says so. How the toolkit gets its speed in the first place: [performance](performance.md).

## What is worth changing

| What costs time | Scripts | How (default) | Gain | Risk |
|---|---|---|---|---|
| Effort | E T R | `CJXL_EFFORT` (`7`), `--effort` | The biggest lever on time. Effort 9 gives 45 MP photos the same size and quality from `d=0.05` to `d=0.5` and costs up to 16 times the time at `d=1`: [effort 7 or 9](file_sizes.md#effort-7-or-9), [performance](performance.md#settings-that-matter-for-speed) | File size only; every check still runs |
| Workers | E D T R | `--workers` (CPU threads, at most 16) | Depends on the machine; with large photos, more than about 8 gains little | None for the data; more workers need more memory, and the memory cap lowers them when it must |
| Memory cap | E R | `WORKER_MEMORY_FRACTION` (`1.0`), `WORKER_MEMORY_LIMIT` (`"both"`) | Depends on the machine | Above what the machine has, a cjxl can fail for lack of memory: the file is an error and nothing is deleted. `0` turns the cap off. [Memory and --workers](README_jxl_recompressor.md#memory-and---workers) |
| Staging folder | E D T R | `TEMP2_DIR` (`None`), `--staging`; opt-in | On the same drive as the destination: no difference measured (the move is a rename). Photos on a hard disk with staging on an SSD: not measured here | Without staging, an interrupted run leaves some outputs done and others not, plus a temporary file the next run removes; the next run goes on from there. With staging, leftovers stay in that folder until `--clean-staging` removes them |

The biggest saving of all is not a setting: let the sync decide what to redo. `--overwrite` redoes everything.

## What can be turned off

Each entry trades a check or an extra for time.

**Read-back of a copy out of staging** (E D T R): `VERIFY_STAGING_COPY` (`True`); settings file or script, no flag. Only a run that does not delete is affected.
- Gain: the encoder, about 0 (+0.16 s over 20 files, noise, because the JXLs are small). The decoder, about 2.2 s per GB written: +47 % on a decode of 20 TIFFs (2.76 GB) to another drive.
- Risk: a copy damaged on the way is not noticed at once.
- Still protected: with `--delete-source` the comparison always runs; on one drive the move is a rename and there is nothing to compare.

**Cautious ICC test** (E, lossy only): `ICC_PNG_STRATEGY` (`"cautious"`), `--icc-png-strategy heuristic`, `always` or `skip`.
- Gain: about 7 s once for each new profile (14.0 s with an empty cache, 7.2 s with the verdict cached), nothing after that.
- Risk: `always` can give a JXL about one stop too dark from a scanner profile. `heuristic` can be wrong both ways. `skip` makes the JXL show wrong colours in some viewers.
- Still protected: the original profile is always kept in the XMP; with a delete, the pixel check catches a black frame.

**Explorer thumbnail** (E R): `EXPLORER_THUMBNAIL` (`"auto"`), `--explorer-thumbnail off`.
- Gain: the encoder, about 0.2 s per 24 MP photo, a quarter of a lossy encode (9.6, 7.1 and 9.9 s with it against 6.7, 7.7 and 6.9 s without, for 8 TIFFs). The recompressor: not measured.
- Risk: none for the data. A viewer then has to decode a whole lossless JXL to draw its icon: 100 lossless 45 MP files in Explorer took 176 s, against under 2 s with the thumbnail ([details](developers/performance_details.md#a-thumbnail-a-viewer-can-show-without-decoding)).
- Still protected: every check.

**JPEG preview in a decoded TIFF** (D): `ADD_JPEG_PREVIEW` (`True`), `--no-preview`.
- Gain: none measured. 10 JXLs took 12.2 to 13.3 s with it and 13.9 to 15.6 s without; it only changes the TIFF's size.
- Risk: none for the data.
- Still protected: every check.

**PNG for cjxl kept in memory** (E): `USE_RAM_FOR_PNG` (`True`), `--no-ram`.
- Gain: memory, not time. `--no-ram` saves about 400 MB per worker and was not slower at 24 MP with 8 workers (6.7 to 7.0 s against 7.8 to 8.0 s). Larger photos: not measured.
- Risk: none for the data; the PNG goes to `TEMP_DIR`.
- Still protected: every check. The transcoder accepts `--ram` and `--no-ram` and ignores both.

**`--buffering`** (E R as a flag and in the settings file; T as a setting only): `CJXL_BUFFERING` (`None`).
- Gain: trades memory for time, see [streaming vs whole-image](README_jxl_recompressor.md#streaming-vs-whole-image-what---buffering-1-costs-measured).
- Risk: file size and memory only.
- Still protected: every check.

**Space estimate** (E R): `--no-preflight`.
- Gain: not measurable over 8 files; it only skips the sample encodes (E) or the free-space check (R).
- Risk: finding out halfway that the disk is full. The run stops and nothing is deleted.
- Still protected: every check.

**`--verify-roundtrip` without a delete** (E R): do not type it.
- Gain: one decode and one comparison per page, about a quarter of an encode (9.3 to 10.6 s against 6.6 to 8.1 s for 8 TIFFs; the encoder only).
- Risk: none, it is an extra you ask for. The delete gates do not depend on it.

**`--restamp-then-sync`** (E): do not type it.
- Gain: it reads the record of every master on each run. Under 0.1 s per up-to-date master (8 masters; a big library was not measured).
- Risk: none.

**MD5 line of a JPEG** (T): `--no-md5` (`STORE_MD5` is `True`).
- Gain: about 0.1 s per JPEG, half the time of the transcode (1.2 s against 2.2 to 2.5 s for 10 JPEGs). The cost is the locked write to `checksums.md5`, not the hash.
- Risk: without the line, a later run with `--delete-skipped` keeps the JPEG ("no checksum to prove it"), and a JXL is never deleted after being decoded to its JPEG. Not worth it.
- Still protected: the real reconstruction before a delete.

**`--no-verify`** (T): do not type it.
- Gain: about 0.1 s per recovered JPEG (1.7 s against 2.7 s for 10).
- Risk: the recovered JPEG is not compared with its checksum line. See below.
- Still protected: the recovery itself still runs and its output is checked structurally.

### `--no-verify` and a delete

`--no-verify` only matters when a JXL is decoded back to its JPEG. With `--delete-source`, a JXL is deleted after such a decode only when the recovered JPEG matched its line in `checksums.md5` in that same run. `--no-verify` skips that comparison, so the run keeps every JXL it decoded and logs `KEEP (the recovered JPEG was not compared with its checksums.md5 line (--no-verify))`. Turning it off saves a little time and removes the delete. The JPEG to JXL direction does not read it.

## Checks the settings file cannot turn off

These are the settings marked **safety** in [settings and options](settings.md#safety-settings). The settings file is never read for them: a file forgotten in your user folder must not be able to disarm the protection of every later run, in every script. A flag turns one off for one run where a flag exists; otherwise you edit the script, which is a decision made on purpose.

**Pixels before a TIFF is deleted** (E): `VERIFY_ROUNDTRIP` (`True`).
- Off: only at the top of the script; no flag turns it off. A run that does not delete never pays for it.
- Cost: about a fifth more time on a deleting run.
- If you do: the delete falls back to a structure check, and a well-formed JXL of the wrong picture could let the TIFF go. Not recommended.

**Pixels before a delete or an in-place replacement** (R): `VERIFY_ROUNDTRIP` (`True`).
- Off: only at the top of the script. A copy to another folder with no delete, and a derivative, never pay.
- Cost: 10 masters, most of 45 MP: in place +27 % to +45 %; another folder with a delete +65 %. Everything already converted, with `--delete-skipped`: 2.0 s down to 1.24 s per file with 16 workers.
- If you do: the same as above. Not recommended.

**Reconstruction of the JPEG before it is deleted** (T): no setting.
- Off: `DELETE_SOURCE_REQUIRE_MD5 = False` (script; JPEG to JXL only) drops the need for the checksum line, not the reconstruction.
- Cost: about 0.3 s per JPEG (about 40 s per GB): 5.0 s against 2.2 to 2.5 s for 10 JPEGs, so it more than doubles the transcode.
- If you do: there is no way to; the reconstruction is what proves the original can come back.

**A damaged JPEG or PNG, and its pixels before it is deleted** (T): no setting.
- Off: there is no way to. The check before the encode runs only on a pixel encode (`--force-convert`, not a JPEG at `--distance 0`); the comparison only before a delete.
- Cost, measured on 8 real JPEGs of 7 to 45 MP (one at a time, cjxl on 32 threads): the check before the encode about 0.03 s per MP (0.54 s at 20 MP, against 1.3 s for its encode at distance 1); the comparison before the delete about 0.045 s per MP (0.86 s at 20 MP). A 16-bit PNG of 24 MP: 0.55 s for its structure.
- If you could: a cut JPEG would become a JXL half grey, and its JPEG would be deleted.

**The integrity record of a JXL** (E D T R): no setting.
- Off: there is no way to; a JXL written with `--strip` carries no record and is used as before.
- Cost: one whole read of the file per check (a SHA-256 of its codestream, about 1 GB/s from a warm cache: 16 masters, 500 MB in 0.52 s; on a cold disk, the time to read the file): before each decode, in-place replacement, thumbnail refresh or restamp, before an existing output is taken as proof, the copy policy's skip in place included, and once after each JXL a run writes.
- If you could: a master with a bit changed on the disk would be decoded into a wrong TIFF, replaced, or let its source be deleted.

**The metadata check** (E D T R): no setting.
- Off: there is no way to; it runs on every output, deleting or not (not on a lossless JPEG archive, a `--strip` encode or a decode in `none` mode, which copy nothing to compare).
- Cost: one ExifTool reading of both files on the kept-open ExifTool and a read of the EXIF directories in Python: 0.04 to 0.12 s per output (measured 2026-12-08), 0.45 s for the first file of a run. A JXL whose ICC profile lives only in its codestream (made from a camera JPEG with a profile of its own, or a JPEG archive) adds one decode of that file to read the profile back.
- If you could: an output that lost a camera's maker note, a caption or the colour profile would let its source be deleted.

**Guards on existing outputs** (E D T R): `OVERWRITE_GUARD`, `UNDATED_OTHER_SCENE`, `PROVENANCE_CHECK`; T also `NEW_EXPORT`.
- Off: `--no-overwrite-guard`, `--undated-other-scene`, `--new-export` and `--provenance` exist, but they are not speed options.
- Cost: one batch read while planning; a re-run of 8 up-to-date masters with the guard off was within noise (under 0.5 s). In a run that deletes, a changed file without a camera's capture time (or whose output has none) is read once more, and its output decoded, to prove that the two are one photo; `replace` asks too, to name what it writes over. A camera's photo with its own time is never read for it.
- If you do: `--no-overwrite-guard` with `--delete-source` exits with 2.

**Thresholds and policies**: `VERIFY_LOSSY_MIN_PSNR`, `VERIFY_LOSSY_MIN_MEAN_RATIO` (E T R) (the encoder and the recompressor ask 32 dB up to distance 0.1, 25 up to 0.25, 22 up to 0.5 and 20 above; the transcoder asks 25 dB, or 18 dB above distance 1; up to distance 0.25 the worst part of the picture is asked too), `ADOPT_MIN_PSNR`, `MASTER_MAX_DISTANCE` (E), and the recompressor's `ON_UNKNOWN`, `ON_REGENERATION`, `JBRD_POLICY`, `KEEP_SMALLER`. None of them changes the time. The thresholds decide what counts as the same picture and which TIFFs a JXL may replace; the policies decide what happens to a file a lossy re-encode would worsen, and have their own flags.

## Do not turn these off

- `EXIFTOOL_STAY_OPEN` (E D T R): ExifTool stays open between commands, about 15 ms a command against about 200 ms for a new process.
- `FAST_COLOR_CONVERSION` (R): converts plain matrix and curve profiles in Python, with no ImageMagick and no temporary PNG ([how it was measured](developers/performance_details.md#the-srgb-copys-colour-conversion-in-python)).

What was measured and left out on purpose: [not done, on purpose](developers/performance_details.md#not-done-on-purpose). What the checks prove before a delete: [what the checks cost](guide_delete_safely.md#what-the-checks-cost).

← [JXL Photo](../README.md) · [All pages](README.md)

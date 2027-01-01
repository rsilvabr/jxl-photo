# jxl-photo — agent notes

## Do NOT touch (dead code)
- `jxl_jpeg_transcoder_HDR.py` and `hdr/` — abandoned HDR side project, kept
  untracked at the repo root (gitignored). Do not read, edit, analyze, or
  commit these files.
- `deprecated/` — superseded scripts, kept untracked at the repo root
  (gitignored; still in the git history). Out of scope for audits, refactors
  and edits.
- `claude/` — stale copies of the active scripts from the v1.7.0 era, kept
  untracked at the repo root (gitignored). They still match on a repo-wide
  grep, so treat any hit there as noise: the duplicated-helper rule below means
  a fix applied to `claude/jxl_*.py` by mistake would look right and do nothing.
- `PIP/` — a PyPI packaging attempt (gitignored) whose `src/jxl_photo/` holds a
  fourth copy of all four scripts, frozen at v1.8.1 and roughly 2 000 lines
  behind each. Same rule as `claude/`: grep hits there are noise. If that
  package is ever published, the copies have to be refreshed first — the
  `pyproject.toml` version is not what the code in it is.

## Active scripts
- `jxl_tiff_encoder.py` — TIFF → JXL (uses `cjxl`). Also accepts
  `--exclude-folders` (folder NAMES, ';'-separated, matched relative to the
  input root as segments). A JXL this run wrote that fails the delete gate's
  round-trip check is an error and is renamed `<stem>_jxlphoto-error.jxl`
  (`ERROR_SUFFIX`, #701, the owner's call) — every failing page, only on a real verdict
  (`_is_verdict`: "could not verify", a check that raised, a page gone are
  `_NO_VERDICT` and keep the old warning) — never the final name, so the next
  run encodes the TIFF again; every finder skips such a file
  (`_is_error_output` in `_iter_jxls` and the transcoder's `_iter_by_ext`). A
  TIFF changed while its page was encoded is an error before the swap, delete
  or not (#699): compared with what THIS page read (`_stat_identity` at the
  start of the page's reads, not the planning's record); a TIFF gone
  meanwhile keeps its JXL. Each page's master takes its own IFD's EXIF
  (#696: `-ifd0:all#` after `-exif:all#` for page 0, `-IFD0:all#<IFDn:all#`
  for page N — `-ifdN:all#` would write IFDN of the master; the `#` on BOTH
  sides, #713: rc5's `-IFD0:all<IFDn:all#` wrote the printed form, and
  Orientation 1 matched "Rotate 180";
  `_exiftool_source(ifd=)` for the MIE container of a `%` path, which holds
  IFD0 and IFD1 only: it is built with the page's values forced into its
  IFD0, `-IFD0:all#<IFDn:all#`, and the encoder's last copy from such a
  container is `-ifd0:all#`, or page 2 and after took other pages' values —
  rc6's reviews S5 and second S2). Since 2.31.1-dev9 (A-029) a TIFF of MORE
  than one page is copied by group instead of `-exif:all#`
  (`_exif_page_copy_args`: ExifIFD + InteropIFD, GPS, the unsafe tags by
  name), the page's OWN ExifIFD/GPS when several pages have one (ExifTool's
  family-5 path `TIFF-IFD<n>-ExifIFD` with `-api SavePath=1`; family 4's
  copy numbers follow duplicates, not pages), and the `%` container the same
  way (`_exiftool_source(layout=)`, `_tiff_exif_layout`); a TIFF of one page
  is copied as before, plus the unsafe tags (A-031). **Since 2.31.1-dev19
  (round 118) that tag-by-tag copy is only the FALLBACK** (the TIFF's
  directories could not be read in Python: a WARNING "EXIF copied tag by
  tag"): the EXIF is the page's own block AS STORED
  (`_exif_blob_from_tiff_page`, common: IFD0 minus the layout tags, the
  pointers and what rides elsewhere -- XMP, ICC, IPTC, 34377, 37724, the
  `jxlphoto-tifftag` privates --, ExifIFD, Interop, GPS, the TIFF's byte
  order, offsets relocated; types 13/16/17/18 and values over
  `_RAW_EXIF_TAG_MAX` go to `left_out` = `Not carried` + the delete keeps
  the TIFF, `_record_unarchived`), written with `-api NoMandatory=1
  -Exif<=<tmp>/src.exif.bin` (`_exif_block_plan`, `_write_exif_block`). **A
  plain maker note never goes through ExifTool** (round 129, #1118, #1119):
  `_maker_note_plain` (common) is True for two kinds only, SilverFast's
  (`LSI1\0`) and text from end to end, whose FORMAT holds no offset (a new
  kind needs that proof, read byte by byte on real notes: the bytes of any
  other may point into the file). It is in the block from the start, at any
  place; the decoder writes it into its page after ExifTool's LAST write
  (`_patch_plain_notes`, before `_maker_notes_landed`): ExifTool picks a
  note's reader by the Make first, takes SilverFast's under Canon, Nikon,
  Minolta, Sony, Hasselblad, Sigma, Asahi... (ExifTool's list, it changes with
  its version) for a directory and refuses every write of a
  TIFF or JXL that holds it. The metadata check wants its exact bytes. Any
  other maker note is copied AFTER the block by ExifTool (SavePath
  `TIFF-IFD<n>-ExifIFD:MakerNotes`; a `%` path reads the SAME way through a
  hard link -- else a copy -- of the TIFF with a plain name in the page's
  temp folder, `_maker_note_source`: the checker's B-1, its MIE container
  wrote nothing for a page inheriting page 0's ExifIFD and the note went in
  raw elsewhere, its offsets pointing outside it); an ExifTool warning about
  it, a failed copy or another reading back (`_maker_note_copy_problem`)
  writes the raw block again (WARNING "Maker note as stored", D-8) with the
  note AT ITS OWN OFFSET (zeros before it, `_RAW_MN_PLACE_MAX` = 60 KiB so
  the block stays a JPEG APP1's size), else anywhere only when
  `_maker_note_inner_pointers` proves no offset inside it depends on its
  place (its own TIFF header, Fuji's), else LEFT OUT (`Not carried`, the
  TIFF held; the `jxlphoto-leftout` mark goes in with one more command, then
  the block last again, #1121) -- never a note whose offsets point outside it.
  Page 0's note ExifTool failed on or warned about, carried as stored, holds
  the TIFF too (#1134: a decode may not give it back): the mark
  `_UNREADABLE_NOTE_MARK`, read again by `_note_skipped_leftout`, since nothing
  else would hold the TIFF in a run that skips that JXL. These EXIF
  writes run LAST, after every other ExifTool write: once a JXL's EXIF holds
  a maker note ExifTool cannot parse, it refuses every later write
  ("[minor] Maker notes could not be parsed" -- dev18 made such a TIFF an
  error). A page >= 1 without its own ExifIFD/GPS gets page 0's and the
  master carries `jxlphoto-exif:inherited` (`EXIF_INHERITED_FLAG`, D-6; the
  decoder's `_is_internal_marker` and a derivative drop it). In a kept-open
  ExifTool, `-api SavePath=1` PERSISTS across `-execute` (a later command on
  the same process runs with it) and `-api NoMandatory=1` does NOT (measured,
  ExifTool 13.59, round 118's check N-5): every command that must not get
  the mandatory tags passes it itself. A page's own XMP
  packet (tag 700) is its master's XMP (`_page_own_xmp`, A-032). The cautious ICC probe (#693): cjxl's own error exit,
  twice, is the verdict "skip" (cached) only when the same command on the
  image WITHOUT the profile works (#783: a cjxl that could not write its test
  file was cached "skip"); a timeout, a killed process, a failing control or
  a djxl failure is "cannot tell" — that file keeps its profile in XMP only,
  nothing cached; its folder is made in `TEMP_DIR`. A GRAY profile is probed
  on a grey image (#731: on an RGB
  one cjxl refused it and every grey profile was "skip"; the cache key's test
  generation is `t=4` (A-047: cjxl's error exit is a verdict only when the
  control without the profile works) — bump it whenever the probe's verdicts may change). A
  page with an extra sample and NO `ExtraSamples` tag (VueScan's RGBI) is
  recorded `jxlphoto-extrasamples:0` (#729, TIFF 6.0: unspecified): every
  reader takes "no marker" as alpha. `--provenance adopt` (#732) proves an
  unmarked archive by its OWN kind (`_jxl_is_lossless`, jxlinfo; unknown =
  the run's distance): lossless = pixel-identical, lossy = `ADOPT_MIN_PSNR`
  (35 dB, a safety setting, never in the overlay — not the delete gate's
  20 dB) AND `_common._parts_differ` is None (3.0.0-beta2: two dark scans are
  58 dB apart whatever they show; asked only through
  `_verify_roundtrip_page(proof=True)`, by the scan and the gate, never where
  "another picture" lets a file go over the JXL, `_old_none_decode_why`), and
  a `DateTimeOriginal`/`SubSecTimeOriginal`/`ImageUniqueID` both
  files carry that differs refuses it first (`_capture_identity_mismatch`);
  a jbrd output (or a box that cannot be read) is never adopted, stamped
  (`_rewrite_master_relation` refuses it, the restamp too) nor proof of a
  TIFF (`_skipped_archive_proof`), and `_jxl_is_lossless` is None for one
  (#799); the gate compares an output adopted THIS run at `ADOPT_MIN_PSNR`,
  with or without `--no-adopt-scan` (`_ADOPTED_OUTPUTS`, `_gate_check_args`,
  the owner's decision #8). **A stamp proves nothing in a later run either**
  (3.0.0-beta2): `_common._stamped_later` tells the marks an encode writes with
  its picture (this toolkit's last tiff -> jxl entry in the History, depth
  before the srcsum and nothing that an encode writes after it) from marks put
  on later (`jxlphoto-stamped:adopt` since then; no History before v2.13.0;
  what cannot be told). Read with the distances (`_read_encode_distance_batch`
  fills `_WRITTEN_OUTPUTS`); the gate gives every other skipped output adopt's
  own check (`_only_a_mark`, `_gate_check_args`), also with VERIFY_ROUNDTRIP
  off (`_page_check_wanted`). So a new token of a master goes AFTER its srcsum
  and into `_AFTER_SRCSUM`. A
  #701 rename that fails tries `<stem> (n)_jxlphoto-error.jxl`, never over a
  file, then deletes the failed JXL (`_set_failed_output_aside`, #741).
  `MASTER_MAX_DISTANCE` (2.31.1-dev3, the owner's call): above it a JXL is
  not an archive — `--delete-source` keeps the TIFF (WARNING, never ERROR;
  `_master_limit_reasons`, read by `_delete_checked_sources` after the
  provenance of a skipped output and before the pixel check, which
  `_check_worth_starting` never starts for it); judged per class
  (`_distance_for`); a skipped output by the HIGHEST `cjxl d=` of its OWN
  whole chain, never the last nor the newest History record only
  (`_read_encode_distance_batch` → `_chain_max_distance`: every History
  entry + dc:Description + Software; a d=1 master recompressed at 0.05, or at
  0 with `--encode-tag off`, is a d=1 image; `False` = cannot tell — also an
  entry that does not parse — = keep, `None` = no entry anywhere = keep unless
  `_jxl_is_lossless`); an explicit `--verify-roundtrip` in a deleting run
  still checks the pages of a TIFF it keeps in `convert_one`, JP-20's code
  and lines (`_verify_page_here`, `_VERIFY_ABOVE_LIMIT`), and the gate checks
  the fresh pages of a source a skipped page keeps
  (`_limit_check_fresh_pages`); a safety setting, in
  `_OVERLAY_SAFETY_SETTINGS` of the four; the JXL keeps `jxlphoto-src`/`srcsum`
  and is never a derivative; the wizard only notes it (`_master_limit_note`,
  the child's setting, no literal, judged by the same floor,
  `_child_distance_floor`); a page this run writes AND an existing master's
  recorded distance are compared through the installed cjxl's floor
  (`_judged_distance`, common: the cautious 0.05 when its version is
  unknown; `_encoded_distance_for`, `_limit_judged`, round 125 and its
  check's B1 -- `d=0.01` and `d=0.05` of one encode get one answer), and a
  limit below that floor is said as such (`_limit_fix`: only `--distance 0`
  meets it, or raise the limit).
  `--strip` / `STRIP_METADATA` with a delete is refused, exit 2, like the
  decoder's `--none` (round 125, B1, the owner's call; the wizard's "Strip
  metadata" conflicts with Delete originals, and `_metadata_gate_why` keeps
  a TIFF under it). `_note_unarchivable_content` records EVERY finding of
  every page (round 125, m2): one finding only made a second loss the
  file's error. **A TIFF that is a reduced copy of the JXL it would replace is
  never encoded over it** (round 128, #1111: `_refuse_decodes_over_master`,
  right before `_guard_existing_outputs`, for every mode, flag and dry run;
  the rules R1-R6 in `_decode_over_master_why`): judged from the TIFF's
  headers (`_tiff_marks`: marks, bits, profile) and the JXLs' marks; only a
  TIFF with neither XMP nor a profile whose JXL HOLDS MORE
  (`_master_holds_more`, asked first: a bare scan whose EXIF was corrected
  goes through, never decoded for it) is compared by its picture (R6, the
  `--none` decodes of v2.31.2 and older). A new mark or a new XMP property the
  encoder writes into a master must be known to `_user_xmp_of` (common,
  `_OWN_KEYS`), or R6 takes it for the user's. A `--depth 8` decode saved again
  at 16 bits is judged by its mark where it names the JXL (`saved16`), else
  by its bits. The refusal is an error, exit
  1 (one line at the function's end makes it a warning). The recompressor has
  the same rule for its own output folder (#1123: `_holds_less_why`, judged by
  the two JXLs' marks, in `_foreign_overwrite_refusals` and in `main()`'s
  strict loop, only for a pair the run would write). Not told apart there: a
  JPEG export archived in the place of a master made from a JPEG, and a JXL
  made from an 8-bit `--none` TIFF of v2.31.2 or older. A source's identity
  (`_record_source_identity`) is taken in `_plan_one`, before its pages are
  read (#1116). **Nor does another photo of the same name** (round 130, #1128,
  #1129): `_refuse_another_photo` in all four scripts, before their guards, on
  the rules of `_find_other_photos` (common): two different capture times
  (`_picture_moments`, `_jxl_says`: raw, one open per JXL, shared with
  `_note_skipped_leftout`) refuse a skip;
  a record that names the same path with another KIND of ending, or a jbrd
  box, is a twin's (never .tif/.tiff, .jpg/.jpeg or a change of case).
  **An overwrite asks for PROOF, never likeness** (3.0.0-beta2, the owner's rule of
  26 December: what can be the only copy of a photo goes only for the same bytes, the
  same picture (`_same_picture`), or a TIFF decoded from that very JXL
  (`_decoded_from`: its `jxlphoto-srcsum`, or its pixel sum where the JXL was tagged
  since; never by `jxlphoto-src`, a path)). Each script has its `proof(case)`; "cannot
  tell" refuses. Likeness (`_scene_correlation`, `_SAME_SCENE_MIN` 0.30, whole picture AND
  middle) is enough only where a camera wrote both times and they differ. "A camera wrote
  it" = `_Moment.camera`: ExposureTime or FNumber, and not in the first ten minutes of the
  day without a fraction (`_by_camera`: both sides, every page); everything else is a
  roll's time, and two equal ones prove nothing. Asked: two different times, in every
  run; no camera's time in both, in a run that deletes (`deleting=True`; #1130)
  and only for an
  output whose record names this source or none, the guard refuses
  the others. The same time by a camera is never asked. What comes of the second is the
  owner's choice (2026-12-23):
  `UNDATED_OTHER_SCENE` / `--undated-other-scene`, "refuse" by default,
  "replace" = written over, every one named in a WARNING (`_say_other_photos`
  returns what is left refused). A safety setting, and it never touches two
  different times (`_OtherPhoto.undated`; of a TIFF's pages those come first).
  **A JXL remembers that its original was deleted** (3.0.0-beta2, `ONLY_MARK`,
  `jxlphoto-only:1`): written WITH the picture by a run that deletes (encoder
  `_only_copy`, the transcoder's `_write_converted_metadata`, the recompressor), never by
  opening a finished JXL again, never into a derivative, an export or a decode (every
  list of tokens that are dropped has it), kept by a re-encode; `_jxl_says(j).only`, in
  the XMP box that is read anyway. `_find_other_photos` treats it as `_aside_left`'s
  "left", but never for a skip, nor where a camera wrote two different times (likeness is
  enough there, as in a run that deletes): the proof in every run, and with the overwrite
  guard off. Not written where a gate is known to keep the source
  (`MASTER_MAX_DISTANCE`, content left out). A compressed Exif or XMP box is read through
  ExifTool, in one batch, only for JXLs about to be written over (`_open_packed`). What a
  plain run writes over unasked (`unasked`) is counted at its end (`_over_unproven`,
  `SUMMARY_UNPROVEN`; the wizard's own line, read by `gui/summary.py`). Older JXLs, and
  originals deleted by hand or by `--delete-skipped`, stay a known issue.
  A refusal never advises "this folder with --overwrite" (`_alone`): it writes over
  the undated older scans beside it.
  The wizard: the review's "Undated photos" row, only with a delete
  (`_undated_applies`), `last_undated_other_scene` in the session and presets,
  never in a task's memory. Refused ones are
  `SUMMARY_OTHER_PHOTO` + the `not_perfect` list (NP_SAFETY: never sent), not
  errors nor `failures`, and exit 1. A copy follows its master: no `scene`,
  but where the run deletes the master (JXL to 16-bit PNG) it is asked like the
  others (#1139). The twin's rule never speaks of a source this toolkit made
  (any `jxlphoto-` mark, #1138): its export, resized copy or decode lies
  beside the master, and after a renamed folder their records differ.
  **Where an original left for `jxl-photo set aside`** and did not come back
  (`_aside_left`, asked by encoder, transcoder and, for the TIFF or JPEG it
  would write over, the way back), the same proof is asked
  in EVERY run and of a skip too: Sync deletes nothing, so a
  scanner that counts from 0001 again wrote over the only copy of the first
  one. Told by the journals in every folder above the photo (by its path and
  its real one: `subst`, a share, a junction, the user's folder) and by the
  window's copies of them (`JXLPHOTO_ASIDE_RECEIPTS`, else the window's own folder,
  `gui/paths.py`) where a
  dated folder was deleted by hand. **What is there and cannot be read is
  "unread", never "nothing left"**: then every photo below without a camera's
  time is asked, and every photo of a run that has its journal only above the
  outputs, or only as a cut copy (by the bytes any of them can be named there).
  A disk that is away is no such doubt where the copy is whole. A place that only
  a copy names, on a network drive that is off, is waited for 3 s (`_aside_off`; Windows
  takes 21), once a run: the wizard tells its scripts (`JXLPHOTO_ASIDE_OFF`). A skip
  is not asked of the very file that left (size and date) nor of a JXL whose
  `jxlphoto-srcsum` names other bytes than those that left (made since), or
  a library exported again would be decoded at every sync. `gui/quick.py`
  asks `_aside_not_by_date`; `gui/routine.py` knows the words of
  `_LEFT_WORDS` and `_ONLY_WORDS` (`_ONLY_COPY`).
  **Whose is the output of a file that is only skipped?** (3.0.0-beta2; until then a
  record that names another folder was only counted: the second roll 0001... in one output
  folder was in no JXL, exit 0). `_whose_output` (common) says it by the record alone: own
  (`_record_names_path`: any drive letter), elsewhere, nothing, unread ("could not be
  read" is never "nothing"). `_find_other_photos` hands each skip that is not "own" to
  `_settle_skips`: ONE file, the smallest, of each (source folder, output folder) is asked
  (`same(case)`: the bytes, then the script's own `proof`, for a rewrite with its old date
  is no other photo; a file that cannot be read or decoded is no verdict), all of a folder
  of 3 or fewer, 12 folders a run, those with new photos first. The same: a renamed folder,
  quiet, exit 0. Not the same: every file of that folder, and each other photo goes to
  `_say_other_photos` like two different times (exit 1). A packed JPEG has no record: asked
  where one of the two names no time, by its line in `checksums.md5`, then by its picture.
  Copies: a file this toolkit made from a master beside it is never asked, one without a
  record by design (`jxlphoto-derived`) neither, and a derivative run asks nobody; an
  export with a record is another photo's only by another scene. The decoder only says
  whether the folder was renamed (it names each TIFF of another JXL anyway, exit 0). A
  probe never admits a delete. Nothing is remembered between runs. The four counts are
  `SUMMARY_SKIPS`, the wizard's own lines, read by `gui/summary.py` (`COUNTED`). A
  library without a doubt reads not one byte more (`test_b2_whose_output.py` counts it).
  No message advises `--no-overwrite-guard` for a file that can be another photo's
  (PRF-22)
- `jxl_tiff_decoder.py` — JXL → TIFF (uses `djxl`). Also accepts
  `--exclude-folders` (same semantics as the encoder's). Smart sync never
  overwrites a TIFF that lacks its own `jxlphoto-src` marker (an original
  master): that is status `"refused"` — NOT `"skipped"`, because a skip
  admits the source to `--delete-skipped`; in a run that DELETES that holds
  with `--overwrite` too (the owner's decision #6, #802), and a marker that
  cannot be read is a refusal; `--overwrite` over a decode edited since is
  said per file and in `Edited TIFFs replaced (N):` (#803, never ERROR). A
  reduced decode (`--depth 8`, `--matrix`, `--basic`, an A2B approximation,
  `--target-icc`) writes `jxlphoto-reduced:<what>` (`REDUCED_PREFIX`,
  `_mark_reduced`, `copy_metadata(reduced=)`), and `--delete-skipped` keeps
  the JXL behind such a TIFF — also one written before the token, by its
  depth, A2B profile or embedded profile (`_skipped_tiff_reduced`, #801).
  A `--none` TIFF carries ONE mark, `jxlphoto-reduced:none:<src>:<srcsum>`
  (`_none_mark_packet`, round 128, #1112: written with the pixels, read back
  by `_none_mark_there`), never `jxlphoto-src`: with that it would be this
  decoder's own output, and it has no pixel record to see an edit by.
  An existing TIFF is judged when
  its group's decode starts; the fresh decode replaces it (locally or out of
  staging) only if it is still the file judged (`_output_changed_since_judged`,
  #560 — an edit saved meanwhile), else `"refused"`. A TIFF vouches for a
  `--delete-skipped` deletion only while its pixel record (`jxlphoto-pixsum`)
  still matches: one WITHOUT a record (decoded before v2.8.1) keeps its JXLs
  (`_decoded_tiff_edited(for_delete=True)`, the gate and its dry-run preview;
  #776, the owner's decision #7) — the sync judges it as before. A TIFF with fewer full
  pages than its group's JXLs is decoded again, not "up to date"
  (`_fewer_pages_than_group`, #703; thumbnail entries are not counted).
  `extract_icc_from_xmp` raises on a failed read (#746): "cannot tell" is
  never "no profile" (the group is an error, its JXLs kept). **Since
  2.31.1-dev20 (round 119, decision #18 revoked) each page's EXIF is its
  OWN JXL's block AS STORED** (`_page_exif_block`, `_page_patch_plan`):
  after tifffile writes the pixels and BEFORE ExifTool, `_tiff_patch_page`
  (common) writes the page's IFD again at the end of the file with the
  block's IFD0 tags (tifffile ignores an extratag of a code it writes
  itself, so they never go through `extratags`), takes out 282/283/296
  when the block lacks them (tifffile's 1/1), appends GPS, Interop and
  ExifIFD (a later page's maker note moved with its offsets,
  `_maker_note_moved`, else left out: WARNING `Not carried into the TIFF`,
  `jxlphoto-reduced:exif`, the JXL kept; what is named there is reported, not
  the group's error: `_unarchived_content_keys`, by page, #1120; ExifTool's
  copy of page 0's CAMERA note lands in every later page's EXIF too:
  `_patch_plain_notes` takes it out again after ExifTool's last write, or puts
  that page's own back, #1133; it waits up to `_HELD_WAIT` s while another
  program holds the TIFF, #1126), changes the pointer LAST, reads
  everything back (`_verify_patched`: other pages untouched, even offsets,
  every value) and puts the file back on any failure (`_patch_undo`); a
  failed patch is METADATA COPY FAILED. Classic TIFF only, under
  `_PATCH_SIZE_LIMIT`. Page 0's maker note is copied by ExifTool
  (`_raw_exif_write_args`: `-api NoMandatory=1 -tagsfromfile <src>
  -MakerNotes`, and a bare `-tagsfromfile` is never sent: it copies
  everything) and `_maker_notes_landed` checks every page's note after it
  (the same bytes with no offset outside, or `_maker_note_relocated`; page
  0's note ExifTool REBUILT -- most camera JPEGs: values reordered, a
  preview outside the note dropped -- by ExifTool's reading of both files,
  `_maker_note_readings_problem`: no value read on both sides differs but
  an offset or `_MAKER_NOTE_PREVIEW_SIZES`; none read, or a failed reading,
  is an error -- round 119's check, B-1, #966; else the file's error; the
  same bytes with offsets outside stay an error without a reading). A
  later page's note moves only when its offsets cannot also count from the
  note itself (`_maker_note_moved`, #968). IFD0's layout tags of another
  image (`_PATCH_FOREIGN_LAYOUT_TAGS`: 530, 512, 515-521, 288/289, #967)
  are never patched; a pointer's code inside an EXIF directory is left out
  (#970). A later page's ExifIFD/GPS equal to page 0's in a JXL
  marked `jxlphoto-exif:inherited` is not written (`_exif_dirs_inherited`,
  `_exif_inherited_jxls`; with no page 0 to compare, everything is, #969). `SampleFormat` (339) rides in the block only when
  every value is 1 or 4 and one is 4 (`_sample_format_kept`), and goes back
  only when its count is the page's samples. A rebuilt dropped page
  (`_rebuild_dropped_pages`) loses tifffile's 1/1 and gets no EXIF. A block
  that cannot be read: WARNING "EXIF copied tag by tag" and the old route,
  which still leaves out, by NAME, the tags the `jxlphoto-tifftag` tokens
  restore (`_restored_tag_exclusions`, #698: ExifTool knows 65000+ by name
  and moved them) and puts back the camera's ExifIFD tags of those names
  with a command of its own (`_restored_tag_exif_copy`, `-wm cg`: a
  group-qualified exclusion deleted the raw ones — ExifTool writes a name
  in one IFD by removing it from the others). The pixel proof
  (`_written_tiff_problem`) and the metadata check run after all of it.
  Its delete gate keeps a lossless JPEG archive
  (a jbrd JXL) and a JXL whose box cannot be read (`_jbrd_box_state`, #745): a
  TIFF of its pixels is not the archive — only the transcoder's bit-exact
  recovery deletes one
- `jxl_jpeg_transcoder.py` — JPEG↔JXL lossless + JXL→JPEG/PNG lossy.
  Never writes XMP provenance markers into a jbrd container (they break
  `djxl --reconstruct_jpeg`; nor does the encoder's adopt stamp or
  `--restamp-moved`, #799); its overwrite guard asks an existing `.jxl`'s
  jbrd box BEFORE any marker (`_foreign_overwrite_filter`, #805: an archive
  by its checksum line, a box that cannot be read refused), the lossless
  route never writes over a `.jxl` without a jbrd box, and the convert route
  replaces a `.jxl` without `jxlphoto-src` only with `--overwrite` typed and
  never when the source is an export made from a JXL (`lossless_route=`,
  `_export_over_master_why`, #804, #1113: one rule, asked by
  `_foreign_overwrite_filter` AND by the strict part of
  `_provenance_filter_inner`; a derivative replaces only a JXL with its own
  whole `jxlphoto-derived` label); both routes refuse a source saved again
  since they began to read it (`_refuse_if_changed_while_encoded`, #1114:
  before the checksum lines and before the swap); the encode delete gate proves bit-exact
  recovery with a real reconstruction before unlinking a JPEG; the lossless
  encode accepts only a JXL WITH a jbrd box — without one it is an error for
  the file (#654: cjxl reads by content, and a PNG named `.jpg` came out as a
  lossy JXL logged as OK), so that path never writes XMP; with cjxl 0.13+
  both paths that write a jbrd archive (the lossless transcode, the convert
  path at d=0 on a JPEG) pass `--jpeg_reconstruction_lfs=0`
  (`_jpeg_archive_flags`, #669): cjxl 0.13 otherwise marks 4:4:4 and gray
  JPEGs for LF smoothing, and djxl 0.12/0.11 then rebuild ANOTHER JPEG — an
  archive must be rebuilt bit for bit by every djxl, never drop it (every
  lossy PIXEL encode of the toolkit likewise passes `--strip_alpha=0` with
  cjxl 0.13+, `_keep_alpha_flags` in the common module, #670: cjxl 0.13
  drops an all-opaque alpha otherwise — the encoder's `invisible_flag`, the
  recompressor's `_keep_invisible_flag`, the transcoder's convert); ships a
  `--repair-jbrd` audit/repair mode for archives written by affected
  v2.0.0–v2.0.3 versions — its "OK" for an archive with a `checksums.md5`
  line means the rebuilt JPEG IS the line's (`REBUILDS ANOTHER JPEG`
  otherwise), and a file it cannot read is `COULD NOT BE READ`
  (`_jbrd_box_state`, common: None = cannot tell), both errors (#738).
  **Every decision about a jbrd box reads `_jbrd_box_state` and handles None**
  as that point's "cannot prove" — the file's error, a refusal or keep, never
  "not a JPEG archive" (#770–#773: the recompressor's planning re-encoded an
  archive held open for an instant; the encoder's guard, the transcoder's
  convert path and auto mode, the same way). `has_jbrd_box` (True/False, a
  read failure = False) stays only for the plan of where an auto run writes
  (`_auto_jxl_output`); `tests/test_auditfix_r1_cannot_tell_files_a.py`
  refuses a new call in a decision. **The decode direction deletes an archive
  only when its recovered JPEG matched the `checksums.md5` line THIS run**
  (`result[3]`, #733; a skipped JPEG without a line is kept too):
  `djxl --reconstruct_jpeg`'s exit 0 is no proof — djxl 0.12/0.11 rebuild
  ANOTHER JPEG with exit 0 from an archive of #669's kind; never put a
  reconstruction back as the decode direction's proof.
  `DELETE_SOURCE_REQUIRE_MD5 = False` relaxes the ENCODE direction only.
  Auto mode: a colour conversion sends jbrd JXLs to the convert group like a
  resize (#735; `_auto_jxl_output`, the wizard's plan, reads the same flags),
  and a JPEG + the archive (jbrd box) whose line is its MD5 are up to date
  both ways, dropped from EVERY list a group is planned from — the convert
  list too (`_archive_pairs_up_to_date`, #737; not with `--overwrite`); only a
  pair one of whose directions would write, or any pair of a colour/resize
  run (the archive's copy would land on its original), is proven — a plain
  run hashes no JPEG (review S6); the archive is bound to its line by content
  (`_archive_of`: self-hash, else a reconstruction), and an archive alone whose
  copy would land on its JPEG is left as it is (`_archives_onto_their_jpeg`).
  The encode direction (JPEG/PNG → JXL) skips the decode-output folders where
  THIS run writes them (`_decode_output_folder_names`: the shipped names
  always; a renamed `RECOVERED_JPEG_FOLDER`, the effective
  `CONVERT_OUTPUT_FOLDER` and `--output-name` in modes 1/3 only (A-083); the
  run's `--export-jpeg-folder` in modes 6/7 only — NEVER a
  settings name for every mode, and never `EXPORT_JPEG_FOLDER` of the script
  or the overlay as a folder skipped whole: a symmetric setup hid the user's
  own JPEG folders, second review R2, and again in modes 6/7 in R8b's first
  fix of A-058. In modes 6/7 that setting's folder is judged FILE BY FILE
  (`_recovered_folder_by_setting`, `_drop_recovered_twins`, A-058/P-04):
  only a file there whose JXL another source of the run also makes AND that
  is PROVEN a copy by its content is left out (`_is_recovered_copy`, R8c,
  dev13: the other source's very bytes, asked FIRST — two reads, no
  checksums.md5 parsed per file, no djxl for a db without self-hash lines —
  else `_archive_of` on that source's archive, its checksums.md5 line being
  the file's MD5; only the files that share an output are hashed, which in a
  folder of recovered copies is every copy and its original, once per run:
  `_RECOVERED_TWIN_PROOFS`, run state, in `_SERVE_FILE_CACHES`; the wizard's
  plan asks the same finder, so its first count pays that too, and says
  where it is: the child calls `_TWIN_PROOF_PROGRESS` when the wizard set
  one, `_child_plan_progress` draws the line through the UI layer at most
  every `_PLAN_PROGRESS_TICK_S` — None in a run and a serve job, R8c-S2) — the
  recovered copy that ended every auto run from the third on with exit 2. Never by the name alone: another photo of that name stays
  a source and the duplicate abort exits 2, as dev11 (dev12's name rule left
  it out, exit 0, never archived); a read that fails is no proof) and mode 4's `JPEG_SUFFIX_REPLACE_DEC` as a TOKEN
  wherever `_replace_suffix_token` puts it — unless it equals
  `JPEG_SUFFIX_TO_REPLACE` (#736). In mode 6 / 7 without a subfolder it
  leaves out JPEG/PNG sources carrying `jxlphoto-derived`
  (`_drop_derivative_pairs(..., overwrite=)`, which reads them with
  `_image_xmp_mentions` — the XMP segment in Python, no ExifTool — only for a
  pair that would write, with `--overwrite`, when `DELETE_SOURCE` is on, or
  whose output another source shares; auto mode does that across its JPEG
  and PNG groups too, `_label_shared_exports`).
  `checksums.md5` lines are filed per output as it
  lands (staging: when its folder leaves staging; otherwise right AFTER the
  atomic swap, never before it — #556). The lock of `checksums.md5`
  (`<db>.lock`, `_append_checksum_line`) is held on Windows by an open handle
  with one byte locked and a marker in the file (#769): a waiter that finds
  the marker and gets the byte knows the writer is gone and takes the lock
  over IN PLACE — never delete it and create another (two waiters deleted
  each other's new lock), never delete it without its own marker in it
  (`_release_checksum_lock(marker=)`); an EMPTY lock whose byte is free (a
  writer killed before its marker: roughly one kill in four to eight during
  a hold) is taken over in place once older than 10 s (`_MD5_LOCK_EMPTY_S`,
  the owner's call: well above the creator's 2 s, below the waiters' 30 s);
  the 120 s rule stays only for an empty lock whose byte is held or cannot
  be tested (an older version's writer, no byte locks); a creator refused
  its own byte for 2 s appends only while the lock file is still empty
  (else another writer took it over: fail closed); an append starts on a
  new line when the file ends without one. A jbrd JXL without its line is
  adopted only by a real reconstruction hashed before and after
  (`_adopt_reconstructed_archive`; never in a dry run, which runs no
  subprocess), and an overwrite across such a lineless archive is refused
  when the reconstruction gives other bytes, and also when it cannot run or
  fails (`_lineless_archive_refusal`, #557; the owner's decision #10, #806:
  nothing then proves the overwrite safe; a dry run runs none and refuses
  none). On the decode direction `--resize-*/--sharpen`
  write DERIVATIVES (`jxlphoto-derived:<recipe>`) — never deleting, refused
  with the bit-exact recovery, `jxlphoto-src`/`srcsum` stripped from the
  copied metadata (a 2048 px JPEG must never prove the master is archived),
  and an existing non-derivative destination is refused. Derivative = resize,
  sharpen or a colour conversion here (`--to-srgb`, `--icc-profile` since
  rc5, #691: `_COLOUR_DERIVATIVE`, `_derivative_output`; `--output-icc`,
  resize or sharpen in the recompressor); a derivative never carries
  `jxlphoto-src`/`srcsum`. `_lossy_decode_keep_reason` keeps a `jbrd` JXL
  against every pixel decode (#692), a master whose 16-bit PNG has another
  profile than the one it carries in XMP (#691's PNGs from older versions: a
  faithful decode embeds exactly that profile, measured) and a master that
  carries `jxlphoto-tifftag` tokens, which no PNG holds (#734) — and one
  whose marks cannot be read: `_source_tags` raises on a non-zero exit or an
  XMP ExifTool could not parse (it asks `-G4 -Warning`: on stderr the warning
  comes only when no tag asked was found), never "no token" (#781). A 16-bit PNG
  export the run did NOT write (skipped) never deletes its master (#747): it
  may have been retouched since — only an export this run writes does.
  Since 2.31.1-dev2 (L2) every JPEG/PNG `decode_to_image` writes carries
  `jxlphoto-pixsum:c1:<md5>` (`_coded_image_sum`: the JPEG's non-APP/COM
  segments and scans, the PNG's IHDR/PLTE/tRNS/IDAT — bytes ExifTool never
  rewrites, so the sum rides in the export's LAST metadata write: never add
  a write after it), and a run about to write over an export whose sum no
  longer matches refuses that file (`_export_edited`, in the worker); with
  `--overwrite` it is replaced, never silently (the owner's call): a
  WARNING per file and `Edited exports replaced (N):` at the end
  (`_EDITED_REPLACED`, `_log_edited_replaced`; never ERROR). No record =
  judged as before; cannot compare = refused. Dropped from every copy
  (`_copy_metadata`, `_derivative_metadata_args`); never written into a JXL
  (a lossless archive of an export holds the JPEG's own XMP as it is); no
  delete gate reads it (#747 stays). A
  self-hash line naming other bytes falls back to the reconstruction in
  `_jxl_binds_to_archived_jpeg` (#757), and `--repair-jbrd` re-files it. Its
  ImageMagick route writes into the short `TEMP_DIR` folder and Python moves
  the file beside the final name (#754: that temp, 37 characters longer than
  the final path, broke from 223 on). A colour-only run
  leaves to the skip logic (`should_process`), instead of refusing, an
  existing output with no derived label whose marks name THIS source
  (`_check_derivative_targets`, `_provenance_ok`) — never forced: such a file
  may be an older version's colour export, a faithful export or the user's
  retouch of it, and nothing tells them apart (second review of rc5, M1).
  Every derivative (resize, sharpen, colour) leaves out a scanner's IR channel
  (`jxlphoto-extrasamples:0`: `-alpha off` in `_output_magick_args`,
  `_master_has_ir_channel`) and drops that marker (#714, rc6); a faithful
  decode keeps the JXL's channels (the owner's call).
  **Since 2.31.1-dev22 (round 121) every lossy output's EXIF is its
  source's block AS STORED** (the JPEG's APP1, the PNG's `eXIf`, the JXL's
  Exif box: `_source_exif_blob`), in ONE `_copy_metadata` for every route
  (`_meta_kind` by content): cjxl's copy is taken out of a new JXL first
  (`_drop_exif_boxes`), the codec's EXIF/XMP out of a JPEG/PNG export
  ALWAYS (`_drop_djxl_png_profiles`, which drops `eXIf` too,
  `_drop_jpeg_codec_metadata`); then the XMP as ONE block
  (`_xmp_copy_args`: `-tagsfromfile <src> -XMP`, `_xmp_block_args` for a
  `%` name; a JPEG's Extended XMP merged in Python, `_jpeg_xmp_merged`,
  which refuses a GUID whose MD5 does not match -- then by name, INFO);
  then `before_final` (the IPTC fill), and LAST one command with every XMP
  edit (gain map/Motion Photo removals, the copied tokens' clean-up,
  `extra`, `final_lines()`: markers, History, pixsum) and the block
  (`_ExifPlan.final_args`: `-api NoMandatory=1 -api Compress=0
  -Exif<=<tmp>/src.exif.bin`). The export's EXIF edits (#623 orientation,
  A-036 IFD1 and sizes, `_stored_size_args`, a resize's sizes, the
  Interop clear of a colour conversion) are split out of the ExifTool
  arguments (`_exif_edit_args`, common) and made on the block with round
  120's editor (`_exif_block_edited`: `orientation=`, `interop_clear=`; a
  value of the same type and count keeps its field's unused bytes). The
  plan falls back, with an INFO line, to "early" (the block first,
  ExifTool's edits after: an edit the editor does not know) or "tags"
  (`_exif_tag_copy_args`, dev21's copy + NoMandatory, `_verify_exif_kept`
  after: a block that cannot be read, or one over `_EXIF_BLOCK_JPEG_MAX`
  for a JPEG); a final command ExifTool REFUSES on the block route runs
  once more as "tags" (`plan.refused`). `plan.check` reads the output's
  block back (`METADATA PARTIAL` otherwise). Two traps: an XMP over 64 KB
  into a JPEG fails as a block ("too large for JPEG segment") and is copied
  by name; an XMP packet ExifTool reads without a word but will not EDIT
  ("[Minor] Duplicate XMP property", Canon DPP) makes it skip the whole XMP
  write of a command with exit 0 (`_xmp_edits_skipped` reads the warning):
  the block is replaced by the copy by name (`-XMP= -tagsfromfile <src>
  -xmp:all`) and everything after the copy runs again, else the file's
  error -- before that, the markers were missing and the codesum check
  failed the file. Since 2.31.1-dev23 (round 121's check M-1, N-2) a
  block ExifTool REFUSES ("Invalid XMP": NULs, text that is not XML, a cut
  packet) or cannot read back is copied by name the same way (INFO `XMP
  copied by name`), "Invalid XMP"/"Error parsing XMP" count as a skipped
  write, and the dc:Relation marks of the last command are read back
  (`_marks_not_written`). `--compress-metadata` makes that command's boxes
  Brotli (`_compress_api`, N-1). A lossy JPEG → JXL also writes the JPEG's IPTC record as
  `jxlphoto-tifftag:33723:7:<hex>` (`_iptc_token_lines`) and a profile cjxl
  turned into an enum as `jxlphoto-iccprofile` (`_icc_token_lines`,
  `_header_fields(...)["icc"] is False`). The #639 retry (`_CJXL_STRIP_EXIF`,
  a second encode) is GONE: a JPEG whose EXIF ExifTool calls malformed,
  maker notes it cannot parse included, converts in one encode. Never add
  an ExifTool write to an output after `_copy_metadata`'s last command.
- `jxl_recompressor.py` — JXL → JXL recompressor (v2.1.0): reads the recorded
  lineage chain (`gen=N | cjxl d=/e= | …`, append-only — the encoder and the
  recompressor both append one entry per encode and reconcile `gen` as
  max(stored, lossy-entry count), never increment), refuses counterproductive
  re-encodes (copy/skip/ask), guards repeat lossy generations via
  `--on-regeneration` (gen ≥ 2 + lossy request — encoder outputs are born at
  gen=1, so the guard must not fire on a file's first recompression), copies
  jbrd JXLs verbatim by default, keep-smaller net; a re-encode puts the
  source's other boxes back byte for byte (`_carry_source_boxes`, common,
  the owner's decision #23, 2.31.1-dev10) except the ones of the OLD
  codestream (`jbrd`, `jhgm`, `jumb`, `jxli`: a WARNING per box — and cjxl
  copies a JXL input's `jumb` and `jhgm` into its output ITSELF, as `brob`
  boxes, so those copies are taken out of the new file,
  `_OLD_BOXES_CJXL_COPIES`: a test of "left out" reads a `brob` by the box it
  holds), and a derivative takes none (the same WARNING); same delete gates —
  the round-trip checks of the outputs that were already there
  (`--delete-skipped`) run in a pool, read in order (`_delete_gate`, as
  `_delete_sources`: `_gate_cheap_checks` is the one copy of pass 1's cheap
  gates, `_gate_check_worth_starting`, `_gate_check_workers`, #812). A
  source of the run is never another item's output (`_abort_on_output_over_a_source`,
  exit 2, #811).
  **Since 2.31.1-dev21 (round 120) the new file's EXIF is the source JXL's
  block AS STORED** (`_source_exif_block`: `_exif_blob_of` in Python, written
  with `-api NoMandatory=1 -Exif<=<tmp>/src.exif.bin`; never `-exif:all#`
  again: it rewrote rationals, added the mandatory tags and moved 65000+
  IFD0 tags, #971). cjxl's own copy of the Exif box is taken out of the new
  file first (`_drop_exif_boxes`: with it there, a maker note ExifTool cannot
  parse made it refuse the next write). ExifTool lays the Exif box out again
  at ANY later write, even an XMP edit (measured, 13.59: same values,
  pointers moved), rebuilds the maker notes it can parse and refuses every
  write after those it cannot, so the block is ALWAYS the file's LAST
  ExifTool write, and the metadata command (`r2`) runs on a file with no
  EXIF yet (what it writes there the block replaces). Its EXIF edits -- the
  #623 orientation reset (274 = 1, IFD1 dropped, 40962/40963 swapped whole:
  a LONG stays a LONG), a derivative's sizes, the visible Software of
  `--encode-tag software` (from the block's OWN value, padding spaces kept)
  -- are made on the block itself, raw, in Python (`_exif_edits_of` reads
  them out of `r2`, `_edited_exif_block`, common `_exif_block_edited`):
  APPEND ONLY, every byte of the block where it was, the maker note at its
  offset; a grown value or a directory that gains an entry goes after the
  end, one pointer changes (round 120's check, M-1/M-2/N-3: dev21 let
  ExifTool make them after the block and lost 5 of the 70 real JPEGs as
  derivatives). A block that would then outgrow a JPEG's APP1
  (`_EXIF_BLOCK_JPEG_MAX`, 65527: djxl cannot write a JPEG of a larger one,
  "Bogus marker length") while the source's fitted is written over its
  unreferenced tail (`_exif_block_free_tail`: past every directory, value
  and maker-note offset; it writes over ZEROS ONLY, or the dropped IFD1's
  directory, values and thumbnail: any other byte that is not zero is
  kept and the tail starts after the last one -- the re-check's M-3, a
  Nikon preview past its note written over; a note whose directory is not
  found or points outside it = cannot tell), else
  -- and for an EXIF edit `_exif_edits_of` does not know -- the old route:
  the block before `r2`, ExifTool's edits after it (an INFO line `EXIF
  edited by ExifTool after the block`); only there can a maker note
  ExifTool cannot parse still be the file's error naming
  `--exiftool-ignore-minor` (`EXIFTOOL_IGNORE_MINOR`, the decoder's D-8
  setting: `-m`, `METADATA WRITTEN UNCHECKED (-m)` per file; refused with
  `--delete-source` and in place, exit 2 -- and by the wizard before the
  HHMM wherever it comes from, `_ignore_minor_source`; not in the
  overlay). An Exif box that cannot be read is the file's error (never a
  file without EXIF); one holding nothing after its offset is no EXIF
  (`_exif_blob_of` gives None: the writer and the verifier agree, N-7), one
  whose offset points past its end an error. The editor refuses (fallback)
  an ExifIFD pointer into IFD0 and an Orientation that is not one SHORT or
  LONG (N-9). The
  metadata check (`_metadata_check`, in `convert_one`) runs before
  `process_group`'s in-place swap. The verifier reads a Software holding the
  record without the spaces before ` | `: only then are trailing spaces no
  difference (`own_record_equal`).
  `--delete-skipped` without `--delete-source` is inert (warning only), like
  the other scripts. An encode record the planning batch could not read is
  "cannot tell", never "no record": the file is left as it is and counted as
  an error (`unread` → action `skip_unread`, #690 — read as unknown origin it
  was re-encoded lossy in place). Its own output folders are skipped by the
  names of its SETTINGS (`_own_output_folder_names`, #710). With an output
  folder of free name inside the input, a file there whose marks PROVE it is
  the output of one of the run's sources (`_own_output_proof`: same
  src/srcsum, the source's record plus a later encode, or the same record and
  srcsum) is not a source (`_drop_own_outputs_from_sources`, before the
  up-to-date check; read only when such a pair exists, 2.31.1-dev11) — ALL OR
  NOTHING: one pair not proven and no file is taken out, the run is judged as
  before on the whole list and A-010's abort names the file and why (never
  take out only the proven ones: the unproven file whose master does not
  write was then an ordinary source, re-encoded in place). One file whose group marks
  cannot be read holds itself and the groups of its folder not proven
  complete (`_MPG_UNANSWERED`, `_in_place_unproven`), not the whole run. A 4th channel
  whose `jxlphoto-extrasamples` says it is not alpha (a scanner's IR) is
  dropped before a derivative's conversion and from the thumbnail (#695,
  #700); a derivative run makes no copy of a scanner's IR MASK page
  (`jxlphoto-subfiletype` & 4, `_is_mask_page`, common, #730 — the
  transcoder's `_skip_thumbnail_pages` too); `_derive_pixels` refuses when
  djxl reported neither profile (#739: "cannot tell" is not "own space"); an
  in-place group held by keep-smaller says so (#742); an existing jbrd output (no markers, ever) is
  overwritten only by its own bytes or by an archive of the same JPEG
  (`_jbrd_overwrite_refusal`, #558 — its verbatim copy may be the only one
  once `--delete-source` removed the source); multi-page groups (jxlphoto-mpg, keyed by folder) delete
  all-or-nothing — the gate must see EVERY planned page, including the ones
  that failed, were policy-skipped or refused, or it cannot veto; group
  markers that could not be read keep every source (the gate's refusal of
  the whole run is an ERROR, exit 1: `_delete_gate` returns it, the owner's
  decision #3) and replace NO in-place file (`_hold_incomplete_in_place_groups`
  → `skip_unread`, and `process_group` when its own read fails: A-085,
  decision #2); pass 3 checks each source and its output again right before
  the unlink, a group's pages all before the first (`_changed_now`, A-014);
  `VERIFY_ROUNDTRIP` (True since 2.31.1-dev6, a safety setting) is the gate's
  switch as in the encoder: a run that deletes or a file replaced in place is
  decoded and compared (`_verify_wanted`; `--verify-roundtrip`,
  `_VERIFY_TYPED`, checks every re-encode; a derivative never), a plain copy
  to another folder is not;
  in-place promotion goes through a temp file in the destination folder plus
  an atomic `os.replace`, never a cross-volume move onto the only copy; a
  group is swapped all or nothing (`_swap_group_in_place`, #752: each
  original set aside as `<name>.<id>.jxlphoto-swap`, the re-encode put in
  place, every original back on any failure) — the second name is a HARD
  LINK (the page's name never goes missing; a rename where a volume has
  none), the swap runs under `_run_with_ctrl_c_held` (common: a press waits
  until the group is done, then goes to the run's handler), every page is
  checked right before it (#559) and must have had its marks read (#753), and
  `_sweep_swap_leftovers` removes a leftover second name of the same file
  and names any other one. A verbatim copy (policy, lossy
  ICC blob, keep-smaller) is proven by size + MD5 against its source
  (`_verbatim_copy_verified`, #755): the container walk refuses another
  program's bare codestream, and the gate takes the MD5 for such a copy. A
  copy that fails (an OSError half-way) is the file's error like any other
  step — keep-smaller's `except OSError` covers only its two `stat()`s (#778).
  `_merge_lineage_blocks` (parity-pinned with the encoder) never dedupes
  inside one field — a repeated `cjxl d= e=` entry is a real generation.
  A DERIVATIVE is `--output-icc` (16-bit colour conversion), `--resize-*` or
  `--sharpen`. All of them: never in place, never deleting, refuse to
  overwrite any destination file that is not one of their own derivatives
  (even with `--overwrite`), re-derive when the recorded recipe
  (`_DERIVED_LABEL`) changes — including the distance/effort suffix
  `/d<d>e<e>` (`REDERIVE_ON_ENCODE_CHANGE`, default True; labels written
  before it carry no suffix and never re-derive for it; `_derived_label`
  itself stays parity-pinned, the suffix is appended in main()) — and drop
  the `jxlphoto-src`/`jxlphoto-srcsum` markers (a derivative must never prove
  the TIFF is archived). `--output-icc`
  replaces the `jxlphoto-iccprofile` token with the target profile; resize/
  sharpen without it keep the source profile and its token (assigned
  explicitly before the ImageMagick pass, re-assigned after the Lab sharpening
  drops it). The source profile is always assigned explicitly before the
  ImageMagick conversion, and a converted PNG without its `iCCP` refuses the
  encode (traps A1-A5 in the plan doc).
  `--rename-from`/`--rename-to` (transcoder semantics) rename the output at
  planning time, so sync/refusals/duplicate aborts see the final name.
  Up-to-date items are set aside BEFORE classification
  (`_mark_up_to_date_items` → action `"skip_uptodate"`: no encode record, no
  jbrd read, never handed to convert_one) — never when deleting, with
  `--overwrite` or in place; a derivative run only sets aside its own
  derivatives with no `_rederive_reason`. A new check that must see every
  planned file has to handle that action (the duplicate abort and the orphan
  sweep count it as a writing item).
- `jxl_photo.py` — interactive wrapper that invokes the 4 scripts via subprocess.
  Menu by task (delivery C of the wrapper redesign): 1 New job, 2 Repeat last job, 3 Presets,
  4 Folder list (manifest), 5 renamed folders (`--restamp-moved`, dry run
  first), 6 Explorer thumbnails, 7 JPEG archives (jbrd), 8 ICC test cache
  (`--clear-icc-cache`), 9 Settings (wrapper defaults, script settings =
  the overlay, reset, move), D dependencies; the beta's letters R/C/S stay
  aliases. A New job = task (`TASKS`) → folder → mode step (`[A]`/`[M]`/
  `[D]`) → quality → review (`_review_screen`). `jxl_photo.py
  encode|decode|recompress|transcode ARGS` runs that backend as if started
  directly (`_run_backend`, runpy, the exe's names; dispatched at the TOP of
  the file, right after `_import_common()` and before the wizard's imports
  and definitions — keep it there: v2.31.0-rc4, 35–40 ms a call — so its exit
  code and Ctrl+C are the backend's own).
- **Flags are spelled in full (v2.30.0):** the four `build_parser` have
  `allow_abbrev=False`. Never turn it back on: the wrapper's checks of the
  expert flags, presets and manifests assume a flag means exactly its name.
- `jxl_photo_common.py` — not a script: the helpers the five share, one copy
  each. It must sit next to them (see "The common module").

## photo-backup depends on this repo (the contract)
The sibling repo `photo-backup` (since its v0.14.0-rc2; JPEG since rc3) runs
jxl-photo to keep a TIFF or a JPEG as JXL in a backup and to make it again on
restore, and it reads the marks this repo writes. What it needs is written
down, item by item (JP-1 to JP-26), in `../photo-backup/docs/jxlphoto_contract.md`
(仕様書). In short:
- `jxl_photo.py encode --version` prints `jxl-photo X.Y.Z` (JP-1); a backup
  refuses a version older than photo-backup's `JXLPHOTO_MIN_VERSION`
  (2.31.0-rc3 since its v0.14.0-rc6: the first that refuses a temp folder with
  a `%`, JP-22, and takes ExifTool's `Error opening file` as a failure, #686;
  a test version counts as older than its release, and test versions of one
  number go by their own number) and a restore one older than
  `JXLPHOTO_RESTORE_MIN_VERSION` (2.30.0, the first whose `jxl_photo.py` has
  `_BACKEND_COMMANDS`).
- `jxl_photo.py encode <TIFF> <folder> --mode 0 --distance D --scan-distance S
  --eight-bit-distance E --effort N --workers 1 --verify-roundtrip` (JP-2):
  every page decoded and compared with its TIFF page before it takes its final
  name (JP-20, since v2.31.0-rc1, `_VERIFY_EACH_PAGE`: `--verify-roundtrip`
  without `--delete-source`; a page that fails or cannot be checked is an error
  and gets no JXL; no djxl = exit before any file; a deleting run checks in its
  delete gate only). The contract test counts the log's `>Round-trip verified
  page N (...)` lines against the JXLs written, and photo-backup marks a
  `CONVERT FAILED` with `(JP-20)` when the error says `round-trip
  verification`: never reword either line without changing photo-backup
  first; one
  `.jxl` per page, page 0 `<stem>.jxl` (JP-3); an uncompressed `xml ` box
  before the codestream (JP-4); `jxlphoto-srcsum` = the first 16 hex of the
  SHA-256 of the TIFF's raw SHA-256 digest (JP-5: NEVER change this formula —
  backups already made check it; add a new mark instead); `jxlphoto-pages`,
  `jxlphoto-page`, `jxlphoto-mpg` on every page of a multipage TIFF (JP-6); the
  distances by class (JP-7); the TIFF untouched (JP-8); no JXL claiming a TIFF
  it could not encode (JP-9; a TIFF with no readable page is an ERROR and
  exit 1 since 2.31.1-dev11, decision #13 — photo-backup's PB-2 takes it); the class marks `jxlphoto-scan:` (a scan) and
  `jxlphoto-origin:tiff8|tiff16`, in the order scan > 8-bit > the rest (JP-17:
  photo-backup derives from them whether a TIFF's JXL is lossless).
- `jxl_photo.py transcode <JPEG> <folder> --mode 0 --workers 1 --effort N
  --force-transcode` writes one `<stem>.jxl`, a lossless JPEG recompression, and
  exits non-zero for a JPEG it cannot keep losslessly (JP-15); `jxl_photo.py
  transcode <JXL> <folder> --mode 0 --workers 1 --format jpeg`, with the JXL
  alone in its folder (no `checksums.md5`), rebuilds the original JPEG byte for
  byte (JP-16) — photo-backup keeps a JPEG's JXL only after checking that
  SHA-256, so never put marks into a JPEG's JXL.
- libjxl's own djxl, stdin to stdout (`djxl - - --output_format jpeg`), rebuilds
  that JPEG from the transcoder's JXL (JP-18: photo-backup's proof right after
  JP-15 and its restore of a JPEG — the jbrd archive must be what a plain djxl
  rebuilds, #669). `jxl_photo.py encode|decode|transcode ARGS` is the backend
  script run as the main program (`_BACKEND_COMMANDS`, `_run_backend`), and
  each backend does the same when Python runs it with `runpy.run_module` from
  its folder (JP-19: photo-backup starts the scripts that way, with its own
  bytecode cache).
- `JXLPHOTO_SETTINGS` set and empty turns the settings overlay off
  (`_settings_overlay_path`, JP-21): photo-backup runs every backup and restore
  with the settings written in the scripts, never an overlay made for the
  owner's presets. Its test looks for the setting's name in the INFO line
  `Script settings overlay: ...` (`_log_settings_overlay`): keep that wording.
- photo-backup never gives jxl-photo a temp folder (TMPDIR/TEMP/TMP; `TEMP_DIR`
  is empty without the overlay) with a `%` in its path, and every backend
  refuses one at its start (JP-22, `_percent_temp_problem`): exit 2 before any
  file is touched, the reason on stderr. The contract test runs an encode and
  a transcode with such a folder and wants exit 2, no file written, the source
  unchanged and a `%` in stderr.
- Since its v0.14.0-rc7 photo-backup converts through `<command> --serve <the
  single call's options>` (encode JP-2, decode JP-10, transcode JP-15, the
  rebuild JP-16), one process per worker thread (JP-23, `_serve`,
  `_serve_job`). It relies on: the first stdout line `{"serve": 1, ...,
  "script": "<backend>.py"}`; a job line with exactly the string keys `id`,
  `input`, `output` (absolute, the folder exists); one answer per job with the
  same `id`, `exit` = the single call's code (WHICH non-zero code is free),
  `error` not empty when it fails — the first ERROR messages, so the JP-20 page
  failure stays in the first two, at most 1000 characters; a job's output
  folder holding what a single call writes; exit 0 when stdin closes; one log,
  `JXLPHOTO_LOG_DIR\<backend>\..._<pid>.log`, with a job's lines written before
  its answer (it copies a failed job's part). Free: `outputs`, the end line's
  numbers, a malformed line's answer, going on after a failed job (it ends the
  process and starts another).
- `jxl_photo.py decode <folder> <out> --mode 0 --workers 1 --depth-policy
  preserve_original --no-preview` gives exactly one TIFF with the original's
  pages and bit depths (JP-10) and leaves its input alone (JP-11).
- With `JXLPHOTO_LOG_DIR` set, nothing is written next to the scripts (JP-12):
  a backup keeps a copy of this folder's top-level `.py` files (+ README,
  LICENSE, docs) and runs it from there on restore, so every runtime file must
  be one of those (JP-13).
**After changing the encoder, the decoder, the JPEG transcoder, the marks,
`_BACKEND_COMMANDS` or `_serve`:**
run photo-backup's contract test against this checkout — `set
PHOTOBACKUP_JXLPHOTO=<this repo>\jxl_photo.py`, then, in photo-backup,
`python -m pytest tests/test_jxlphoto_contract.py -v` (about 30 s). A failure
names its item; the contract doc's table of versions says which jxl-photo
version passes which items. A change on purpose to an item: photo-backup
changes first.

## Settings are never hardcoded
- Every script's user-editable settings live at the TOP of the script
  (`EXPORT_MARKER`, `EXPORT_*_FOLDER`, `DELETE_CONFIRM`, `TEMP2_DIR`, ...).
  Code must READ those constants — never repeat their default as a literal
  (`"_EXPORT"`, `"16B_JXL"`, `"path"`). A literal equal to the default passes
  every test and silently discards the user's edit. Two cases that shipped
  into review in round 43: the transcoder's `main()` reset its globals to
  literals, and the wrapper omitted `--export-marker` when it equalled
  `"_EXPORT"`.
- Resetting run-scoped globals: restore the import-time snapshot
  (`_RUN_DEFAULTS`), then apply the flags one way.
- The wrapper reads a child's setting from the child module
  (`_child_setting`); a shipped default may appear only as the fallback when
  the child cannot be imported. It always passes its own marker to the child.
  Effort, JPEG quality and the TIFF → JXL distance too (decision #26,
  2.31.1-dev8): `ToolConfig.default_effort/quality/distance` are None = the
  script's (`_child_default`/`_workflow_or_child`), written to the file only
  when chosen; a stored 7 / 95 / 0.1 (the wizard's old Enter values,
  `_OLD_WRAPPER_DEFAULTS`) reads as not chosen — unless its name is in
  `ToolConfig.chosen_defaults` (R5-S4, 2.31.1-dev12: menu 9 → 1 adds the name
  of a value it stores; the key is written only when not empty, and a name
  whose value is None goes).
- **The script settings overlay (Phase 4).** Right after its settings block
  (just before `SCRIPT_DIR`, so before `_RUN_DEFAULTS` / the decoder's
  per-run snapshot), each child calls `_apply_settings_overlay(globals(),
  "<module>", _OVERLAY_SETTINGS, _OVERLAY_DERIVED)` on its section of the
  JSON file (`JXLPHOTO_SETTINGS`, set but empty = off; else
  `.jxl_script_settings.json` next to the scripts, gitignored; else the
  home folder). The overlay value IS the script's setting: the per-run reset
  restores it, the wrapper's `_child_setting` sees it. Only names in that
  script's `_OVERLAY_SETTINGS` (kind + range/choices, checked by
  `_overlay_value`) are taken — a new setting is NOT overlay-able until it
  is listed there, and `tests/test_settings_overlay.py` checks every spec
  against the script's own value and every choice against its flag's.
  `_OVERLAY_SAFETY_SETTINGS` (identical in the four: deletion,
  confirmations, guards, provenance, verification thresholds, `OVERWRITE`,
  `STRIP_METADATA`, `AUTO_REPAIR_JBRD`, `EMBED_ICC_IN_JXL`, and since 2.31.1-dev11
  the recompressor's `ON_UNKNOWN`, `ON_REGENERATION`, `JBRD_POLICY`,
  `KEEP_SMALLER`) is never taken; never list one of
  those, a marker constant (`*_PREFIX`, `*_FLAG`) or a value computed at
  import (`PIL_MAX_IMAGE_PIXELS` feeds `Image.MAX_IMAGE_PIXELS`). A setting
  computed from another (`EXIFTOOL_TIMEOUT = CJXL_TIMEOUT`) goes in
  `_OVERLAY_DERIVED`. `setup_logger` logs the audit line
  (`_log_settings_overlay`). The sibling readers of #565
  (`_sibling_str_settings`, the encoder's `_decoder_output_folders`) add the
  overlay's folder names. Helpers parity-pinned. The suite (conftest) and
  the battery run with `JXLPHOTO_SETTINGS=""`; the battery's
  `--settings-overlay <file>` runs with one. The wrapper's menu S edits the
  file from the child's own table (no copy of types in the wrapper), then
  applies it again to the scripts the wizard has imported
  (`_refresh_child_overlays`: from `_SETTINGS_OVERLAY["script"]`, the values
  each script had before the overlay, and `_RUN_DEFAULTS` follows) — the
  wizard reads its children's settings in process and sends some of them on
  the command line, where they win over the file (#716).

## The common module (`jxl_photo_common.py`)
- The helpers the scripts share live there, ONE copy each (plan
  `AI_tools/261112_Claude_plan_common-module.md`, branch `common-module`).
  **Where this file calls a helper "parity-pinned" in two to five scripts,
  it is now that one copy in `jxl_photo_common.py`**: fix it there, once.
  It sits next to the five scripts and ships with them: the exe's
  `scripts\`, `jxl-photo_LOCAL`, `tools/ui_tour.py`'s app folder.
- What stays per script ON PURPOSE: each script's own logic (`main`,
  `build_parser`, `process_group`, `convert_one`, `resolve_output`, the
  encoder's and the transcoder's finders, ...); `_derivative_metadata_args`
  (only the recompressor rewrites the CreatorTool ICC for `--output-icc`),
  `_cjxl_buffering_flag` (the transcoder's differs), `_would_skip`
  (encoder-only since #638); and `_import_common`, which loads the module. A
  helper that becomes identical in two scripts goes to the common module,
  never into both. `setup_logger` is common (each script names its logger in
  `_LOGGER_NAME`; the transcoder's last line says `Log:`,
  `_LOG_SAVED_LABEL`), and so are the decoder's and the recompressor's JXL
  finders (`_iter_jxls`, `find_jxls_mode6/7`: the `EXCLUDE_FOLDERS` filter
  runs where the script has that setting) and `_abort_on_duplicate_outputs`.
- The prose that explains a name the common module defines sits over its
  definition THERE, once; a script keeps the bare binding (and its section
  header). Prose about a setting or state that stays in the script stays
  with it.
- Each script loads the copy in ITS OWN folder (`_import_common`, the one
  helper every script keeps, parity-pinned) — never another copy found on
  `sys.path`: a test or a pre-fix proof loads scripts from another folder,
  and the exe also carries a frozen copy. A missing one or one of another
  `TOOLKIT_VERSION` is an `ImportError` with the way out ("copy every file
  of the release together") — a script run on its own prints that line and
  exits, without a traceback; an in-process import still gets the
  `ImportError`. The wrapper's version warning lists it with the children
  (`_VERSIONED_CHILDREN`).
- **Two kinds of function.** A pure helper (reads nothing from the script)
  is bound by name: `X = _common.X`. A helper that reads a setting, the
  logger, `__file__`, the run state or calls another toolkit helper takes
  the script's namespace `g` as its first parameter and reads all of it
  through `g` at CALL time (`g.TEMP_DIR`, `g.logger.warning(...)`,
  `g._run_captured(...)`); the script keeps a one-line shim
  `def X(*a, **k): return _common.X(_G, *a, **k)`. Why: the overlay, the
  per-run reset (`_RUN_DEFAULTS`) and the wrapper's `_with_child_marker`
  change the SCRIPT's globals; a test's `monkeypatch.setattr(enc, ...)`
  must reach the code; each script logs to its own logger (a
  `getLogger("jxl_photo_common")` has no handler); `_history_args` writes
  the script's name (`g.__file__`) into every photo's xmpMM:History. The
  state (caches, staging holds, the abort flag, `_planned_outputs`) stays
  defined in each script and is read through `g`: the suite loads the four
  modules in one process.
- **Never** a setting there (the settings stay at the top of each script),
  never `__file__`, `__name__`, `logger` or `globals()` read directly
  there. `tests/test_common_module.py` enforces it, plus: every global read
  there is defined there (a moved helper with a bare `TEMP_DIR` would raise
  NameError only on its rare path), one copy only (a script binds or shims
  a common name, never defines it again). `tests/test_common_g_reach.py`:
  every `g.<name>` a script can reach in common exists in that script (an
  AttributeError otherwise, on the rare path only).
- **Test doubles.** A test patches the SCRIPT (`monkeypatch.setattr(enc,
  "_run_captured", fake)`, or `enc.time` / `enc.subprocess`), as before. A
  `g`-function sees it through `g`. For the names the common module reads
  DIRECTLY (a pure helper, a standard module), conftest mirrors the double
  into the common module for the test, when the common code that script
  uses reads that name — the moved code sees what it saw when it lived in
  the script. The mirror sits on `pytest.MonkeyPatch.setattr` itself, so a
  `MonkeyPatch.context()` is covered like the fixture. The `mock.patch`
  forms (`patch.object(enc, "X")`, `patch("jxl_tiff_encoder.X")`) cannot be
  mirrored and are refused statically (`tests/test_common_module.py`).
- Moving a function there: every copy byte-identical first; a function that
  reads nothing from the script is bound by name, any other one takes `g`
  and reads every script global through it; run state stays in the script
  (an UPPERCASE name can be state too: `_STAGING_HOLDS`); a constant moves
  only when it is identical, internal (never a setting, never run-scoped)
  and not built from a constant that stays (`GUARD_DOC_URL` reads
  `TOOLKIT_URL`).
- A pre-fix proof extracts `jxl_photo_common.py` from the same commit as
  the scripts (see Verification).
- **The integrity record (`jxlphoto-codesum`, round 115, #946).** Every
  NEW reader of a JXL calls `_codesum_refusal` before it decodes the file,
  replaces it, or takes it as proof that a source is archived (a reason
  string = refuse, keep the file, ERROR or KEEP; "unread" is refused like
  "bad"). Every writer of a pixel encode reads `_codesum_token` of the
  fresh codestream right after cjxl, writes it with the other marks, and
  calls `_own_codesum_problem` after its LAST mutation (thumbnail, box
  reorder, move). Every list that filters a source's dc:Relation before
  copying it (derivatives, re-encodes, exports) includes `CODESUM_PREFIX`,
  or the new file carries a record that is not its own. A jbrd archive
  never carries one (`_codesum_problem` treats a token there as "none").
  Stub JXLs in tests take `@pytest.mark.usefixtures("codesum_unchecked")`.

## Architecture gotchas
- **Every output is read back: the metadata verifier (round 117, 2.31.1-dev18,
  U-29 base; ENFORCED since round 124, 2.31.1-dev24).** `_metadata_diff(g, src, dst, route, src_page=0,
  dst_page=0)` (common) compares an output with its source by READING both
  files, never by trusting the writer's exit code, and returns a list of
  `(group, key, kind, detail)`, kind `lost`/`changed`/`added`/`unread`, and
  `bytes` (a maker note whose bytes differ, said next to ExifTool's reading of
  it: ExifTool reads no unknown tag nor what a binary value holds, and it
  legitimately moves a maker note's data and corrects its offsets when it
  rewrites a file): (a) the EXIF directories raw (`_exif_dirs`: a TIFF page,
  a JXL `Exif` box -- a `brob` one through `exiftool -b -Exif`, there is no
  brotli module --, a JPEG APP1, a PNG eXIf), IFD0/ExifIFD/GPS/Interop tag by
  tag, type, count and canonical bytes, BOTH ways (a tag added is a
  difference); (b) ONE ExifTool reading of both sides (`_exiftool_readings`:
  `-q -q -j -n -G0:1 -a -struct -api StructFormat=JSONQ`, every value as TEXT,
  groups `_DIFF_GROUPS`, keys through `_diff_keys`, which keeps a two-part key
  such as `IPTC:Keywords` whole, and a second record's `IPTC:IPTC2:...` --
  cutting it made the tiff-workflow's comparator blind to IPTC and Photoshop,
  its B-1); an XMP key is compared as exact text, and the XMP packets are
  ALSO read as stored, in Python (`_xmp_packets`, `_xmp_text_map`): a value
  ExifTool converts on reading (`10/2500` and `1/250` are both 0.004 to it, a
  date) is compared as the file writes it (simple properties and arrays; a
  struct only through the reading); (c) an inventory: `jxlphoto-tifftag`
  tokens, the IPTC 33723 and Photoshop 34377 blocks, the ICC bytes (a profile
  only in a JXL's codestream: its enum colour encoding read from the header,
  `_header_fields(...)["colour"]`, no profile = sRGB (a PNG's lone `gAMA` =
  its gamma, `_png_gamma_colour`; a PNG whose colour is in `sRGB`/`cHRM`/`cICP`
  chunks is carried by tokens, `_png_named_colour_chunks`); an ICC blob there
  is read back with djxl `--orig_icc_out` (`_codestream_icc_blob`, round 124;
  cannot read = `unread`); an enum and libjxl's or littleCMS's generated
  profile of the same encoding are the same (`_libjxl_profile_colour`,
  `_same_colour`: a gamma within 50 of 1e7), `_codestream_icc_diff`), the page
  count, and round 116's
  `_jpeg_left_out`/`_png_left_out` (transcoder only); (d) the structure
  tokens: against the TIFF page in `tiff->jxl` and `jxl->tiff`
  (`_structure_token_problems`, which RUNS the rule functions of the dict
  `_STRUCTURE_TOKENS` since round 118, R-5 -- to add a structure token, add
  its `_st_*` rule there and a mutator; in `tiff->jxl` the group, thumbnail,
  scan (only when the encoder plans one) and provenance tokens are held too,
  `_PROVENANCE_TOKEN_RULES`), and
  every `jxlphoto-*` of the source kept with its values in `jxl->jxl`, except
  those in `_TOKENS_ELSEWHERE`, `codesum` on a recode (`_RECODE_MAY_CHANGE`)
  and the derived list (`_DERIVED_TOKENS_MAY_CHANGE`) (a token the output adds
  is the writer's own mark, not compared). `_metadata_check(g,
  src, dst, route, pairs=None, name=None)` wraps it for the scripts: ONE INFO
  line `metadata check: N difference(s) (<route>)` per output, each
  difference at DEBUG, `metadata check: could not run (...)` when the diff
  itself raises. **Since round 124 every route is enforced**
  (`_METADATA_ENFORCE`, the owner's D-5). Each difference gets one of three
  verdicts (`_metadata_verdicts`):
  - DECLARED (`_MAY_CHANGE`) is silent.
  - REPORTED (`_REPORTED`) is one WARNING `Metadata left out | <file> | ...`
    per output (`_metadata_left_out`). The sources go in the script's
    `_METADATA_LEFT_OUT`, and every delete gate AND the recompressor's
    in-place swap keep them (`_metadata_keep_reason`).
  - Anything else, and a check that cannot run, raises `_MetadataMismatch`:
    the file's error. Its text never says "round-trip verification" (JP-20).
  So a call to `_metadata_check` CAN raise: it sits after the output's last
  metadata write and BEFORE its final name / its verdict, and everything
  passed to it must be computed without raising. An output a run did not
  write (a `--delete-skipped` gate's, an adoption's) is judged with
  `_metadata_judge(..., existing=True)`: it never raises, "left out" or
  "unexpected" keeps the source, and it does not ask for the toolkit's own
  marks an older version did not write (`_EXISTING_OUTPUT_TOKENS`). Counted
  in `Metadata: N file(s) with something left out, M with an unexpected
  difference` (`_log_metadata_summary`, WARNING) and in `##JXLSUM##`
  `metadata_left_out`/`metadata_unexpected` (`_metadata_summary_keys`). The
  run-state sets (`_METADATA_LEFT_OUT`, `_METADATA_LEFT_OUT_FILES`,
  `_METADATA_UNEXPECTED_FILES`, the transcoder's `_XMP_BY_NAME` and
  `_EXIF_BY_TAG`) are in `_SERVE_FILE_CACHES`. Not called for: the
  transcoder's lossless `jbrd` route, the encoder under `STRIP_METADATA`
  (which therefore never deletes: `--strip` with a delete is refused, exit 2,
  round 125's B1, and `_metadata_gate_why` keeps the TIFF under it), and the
  decoder in `none` mode or after a failed metadata copy. **No real file of
  the owner's fixtures may give an unexpected difference** (measured over
  every route in round 124): a new one there is a finding to fix in the
  writer or the reader, never a `_MAY_CHANGE` entry. An ExifTool below
  `_EXIFTOOL_MINIMUM` (12.71, D-12: no `NoMandatory`) warns once, and the
  mandatory tags it adds are reported (`if_old_exiftool`). Stub JXLs in
  tests take `@pytest.mark.usefixtures("metadata_unchecked")`.
  An existing output an older version wrote, before its route wrote the
  EXIF as stored (`_EXIF_AS_STORED_SINCE`, read from the last
  `SoftwareAgent` of its `xmpMM:History`, `_written_before_as_stored`),
  passes the raw EXIF differences that version's ExifTool copy made without
  changing a value (`_old_copy_same_value`, marked `_OLD_COPY_MARK` by
  `_metadata_diff`): the mandatory tags at ExifTool's values
  (`_EXIFTOOL_MANDATORY_VALUES`), tifffile's 1/1 and the lost 531 on
  `jxl->tiff`, a rational of the same value, SHORT<->LONG, a GPS angle
  rewritten in seconds, `GPSProcessingMethod` given its ASCII header, an
  ASCII without trailing spaces, a blank `UserComment`, `CFAPattern`'s
  dimensions in the other byte order. Each entry is measured on real masters
  and has a test where the same key changes otherwise; never widen it to a
  loss. A maker note of the source's size passes only when every byte that
  differs lies in an offset moved with it (`_maker_note_relocated`), against
  the source's bytes or ExifTool's own extraction of them
  (`_maker_note_exiftool_copy`: ExifTool repairs a malformed note at the same
  size; a failed extraction is no proof), whatever ExifTool reads; one
  ExifTool reads nothing of passes as "reported" only when it differs inside
  its PrintIM block (`_printim_drop_only`), else `_MN_NOT_PRINTIM`.
  The rules that keep it from going blind:
  - **Its lists live in ONE place** (common, next to the function):
    `_TIFF_STRUCTURAL_TAGS` (layout tags never compared), `_MAY_CHANGE[route]`
    (`(group, key) -> (reason, condition)`: what the route changes on
    purpose, the tokens a route rewrites among them, group `tokens`),
    `_OWN_KEYS` + `_OWN_RAW` (what the toolkit itself writes and how each is
    read; its `jxlphoto-`, `IFD1`, `EXIF:Software` and `route` entries are
    labels the doc test reads, the code decides by exact key),
    `_STRUCTURE_KEYS` (keys that describe a container's storage; it only
    grows with a test), `_TOKENS_ELSEWHERE`,
    `_MAKER_NOTE_OFFSETS` (compared by presence) and
    `_METADATA_ENFORCE[route]` (same keys as `_MAY_CHANGE`), and
    `_REPORTED[route]` (same shape as `_MAY_CHANGE`). Every rule that matches
    a difference is tried: the exact key, the group's `"*"` and `"XMP-*"` (an
    exact rule must not shadow the group's; round 125 gave tags 37724, 50740
    and 34377 exact rules of their own so a "Not carried" tag is not said to
    be over the tag box's limit). A condition may be a tuple (any of them
    holds). Its conditions, read by `_metadata_verdicts` only: general
    `if_lost`, `if_added`, `if_unread`, `if_old_exiftool`; XMP copied by name
    `if_xmp_by_name`, `if_xmp_by_name_unread` (the transcoder's
    `_XMP_BY_NAME`); pages and large tags `if_later_page`,
    `if_over_box_limit`; EXIF `if_source_exif_unread`, `if_not_carried` (what
    the encoder logged `Not carried`, `_unarchived_content_keys`: ONLY the
    keys the line names, every finding of every page since round 125),
    `if_exif_by_tag` and `if_exif_by_tag_unread` (the transcoder's
    `_EXIF_BY_TAG`: the EXIF went by tag); origin `if_origin_unread`
    (`_ORIGIN_UNREAD`); maker note `if_note_unparsed` (`_MN_NOTHING_READ`,
    which the decoder's `_maker_notes_landed` leaves to the verifier),
    `if_note_not_printim` (`_MN_NOT_PRINTIM`); ICC `if_icc_from_exif`
    (`_ICC_FROM_EXIF`, `jxl->tiff`). `_MAY_CHANGE`'s conditions add
    `if_reduced` (a `jxlphoto-reduced:` decode), `if_incomplete_allowed`
    (`ALLOW_INCOMPLETE_GROUPS`) and `if_lost_pointer` (a private tag that is
    a pointer). `tests/test_crossfix_r124_metadata_enforced.py` checks every
    condition is known and every entry has its reason. Never exclude a key anywhere else, and never add an
    entry to make a count go to zero: an entry needs a reason in its text and
    a test that the SAME key still shows when it changes for another reason.
    A field added to the table "The fields at a glance" of
    `docs/metadata_written.md` must be in `_OWN_KEYS`
    (`test_every_field_the_doc_says_the_toolkit_writes_is_an_own_key`).
  - **A new thing compared is a new unit:** add it to `_VERIFIER_UNITS` AND
    give it a mutator in `MUTATORS` of
    `tests/test_crossfix_r117_metadata_verifier.py` that changes ONLY that
    unit in an output and wants a difference in its group
    (`test_every_unit_has_a_mutator` fails on a unit without one). Nothing
    ties `_VERIFIER_UNITS` to the code: listing the unit is the coder's job.
  - **A route is a key of `_MAY_CHANGE`** (which gives it its
    `_METADATA_ENFORCE` key) and a case in the wiring test (`WIRING`); a
    route name that is not there is an `unread` difference, and
    `test_n9_every_route_a_script_passes_is_known...` reads the routes the
    scripts pass. `tiff->tiff` and `jpeg->jpeg` exist for the tests only.
  - **A side that cannot be read is an `unread` difference, never "the
    same".** Every new reader follows this; returning an empty value for
    something unreadable is the bug to avoid (round 117's check found three:
    an XMP ExifTool cannot parse, a profile only in a codestream, a tag too
    large to load; and a file that cannot be opened was `unread` with a
    misleading message).
  - **Never change `-G0:1`, `StructFormat=JSONQ`, `_DIFF_GROUPS` or
    `_diff_keys` without running the key-format tests on a real reading**
    (`test_a_real_reading_names_iptc_and_photoshop_keys`,
    `test_n10_a_maker_note_is_read_under_its_brand_without_the_owner_s_files`,
    and `test_a_real_maker_note_is_read_under_its_brand` with the owner's
    fixtures present).
  - **The cross-review's findings are `xfail(strict=True,
    raises=AssertionError)` tests** (`test_finding_A_2a...` to `C_4c`): each
    asserts the finding's differences are NOT there, so it fails today. The
    round that fixes one sees it XPASS (a failure under `strict`), removes
    the mark, and replaces the assert with a positive one (no difference in
    that group, or the exact list left) -- a bare `assert not finding` also
    passes when the verifier stops seeing. Never remove a mark because the
    count changed for another reason.
  - **Known blind spots at 2.31.1-dev24** (after round 124; remove
    each here when closed): not compared at all: IFD1, SubIFDs (330; the
    encoder's page analysis is the ONLY thing that covers SubIFD images, so a
    TIFF must be the file that analysis read, #1116), a
    JXL's other boxes (`jumb`, `uuid`, `jhgm`), and whether an export's IPTC
    fields really reached its XMP; a maker note ExifTool REBUILT (another
    size) is judged by ExifTool's reading of both: its unknown tags and
    binary values are not compared one by one (a note ExifTool MOVED, every differing byte an
    offset grown by the move, is `_maker_note_relocated`: not a difference;
    the same bytes at another place are counted by their offsets that now
    point outside the note, `_maker_note_pointers_outside` -- a note that is
    not an IFD at the usual places is not counted, and on a TIFF page >= 1
    the note's ExifTool reading is not compared, the reading being IFD0's);
    a value ExifTool converts on reading inside an XMP struct; of two XMP
    packets in one JPEG only the first; in `tiff->jxl`, a later page that
    lost BOTH `jxlphoto-mpg` and `jxlphoto-pages` (nothing then says it was
    in a group), and on `jxl->tiff` every `lost` token (the depth and page
    tokens are the decoder's choice); an XMP property ExifTool renames on
    reading that is not in `_XMP_READING_NAMES` (14 names, checked against
    a real reading) is said twice; only the first ExifTool warning is read;
    a hung ExifTool holds a worker up to `EXIFTOOL_TIMEOUT` before it is
    `unread`; on `jxl->tiff` a later page is compared with ITS JXL, whose
    XMP is page 0's (the encoder gives every page's master the file's XMP
    when the page has none) while the decoded TIFF holds XMP on page 0
    only: those XMP keys show as `lost` on pages >= 1 (12 to 67 on the
    owner's multi-page scans), a count that is not an EXIF difference;
    a page rebuilt from a dropped-page record has no JXL of its own and is
    not compared; on `jxl->tiff` page N >= 1 of a JXL marked
    `jxlphoto-exif:inherited`, a directory equal to page 0's is taken as
    inherited (not written, not counted) -- a page whose OWN ExifIFD
    happens to equal page 0's byte for byte cannot be told from it; a page
    of a split written before `jxlphoto-pages` (a group mark, no count) has
    its page count not compared in `jxl->tiff`.
- **djxl returns a lossy ICC-blob file in LINEAR sRGB**: never paste/assign the
  original ICC without checking `--icc_out` == `--orig_icc_out`
  (`_djxl_icc_args`/`_decoded_in_original_space`, parity-pinned in all four
  scripts). The correct decode is a float PFM CONVERTED to the original
  profile; the decoder fails closed when magick is absent. The decoder's
  `--matrix` (since 2.31.1-dev9, A-033) requires djxl's `--icc_out` to BE
  linear Rec.2020 (`_is_linear_rec2020_profile`; for a lossless master djxl
  converts but names the old profile) or the page is an error, and
  `apply_icc_transform` raises instead of returning the pixels unconverted.
- **Full-size decodes stay in memory (round 87, v2.30.2-rc2).** The
  round-trip check before a delete (#673), the recompressor's profile probes
  (#674), the jbrd gate's rebuilt JPEG (#679), a derivative's source (#680)
  and the decoder's pixels (#681: roundtrip and none modes, `basic` and an
  ICC blob keep the PNG) come from djxl's stdout (`_run_to_memory`;
  `_pam_header`/`_pam_array`, common), never a 16-bit PNG in `TEMP_DIR`
  (230 MB and 8.6 s of libpng deflate per 45 MP page). djxl writes a PAM/PPM
  at the FILE's depth whatever `--bits_per_sample` says (0.12 and 0.13; only
  its PNG writer obeys), so every reader checks MAXVAL (255/65535 only, a
  12-bit file keeps the PNG), a decode that gets no PAM at all keeps the PNG
  too (djxl writes none for 32-bit float samples, #683: a failed PAM decode
  never raises before the PNG route has run), and a route that asks another
  depth keeps the PNG
  (an 8-bit decode of a 16-bit master fed the PAM's 16-bit samples came out
  up to 46 levels apart; since 2.31.1-dev10, A-025, the transcoder's colour
  conversion asks a 16-bit decode like a resize does, so a full-size sRGB
  JPEG of a 16-bit master takes the memory route too, and the output depth
  is applied at the end). A derivative takes the memory route only
  for an RGB/RGBA master with its ICC in XMP decoded in its own space
  (`_decode_in_memory_for_magick`, `_decode_in_memory_for_derivative`); a JPEG
  then gets the master's EXIF resolution from `_jfif_density_args` (the PNG's
  EXIF gave it to ImageMagick before), and anything else or any failure keeps
  the PNG route. The master's tags a derivative reads come from ONE cached
  exiftool process (`_source_tags`: keyed by path, size and mtime_ns, only for
  a file unchanged for 5 s). The decoder writes the JPEG preview as page 1 of
  its FIRST TiffWriter (`_jpeg_preview_array`; `_preview_page_kwargs` passes
  `metadata=None, software=''`, like every page, so `copy_metadata` runs no
  `-ifd1:` clean-up, #682) — never rebuild the finished TIFF for it again.
  ExifTool writes a whole temporary copy of a TIFF for ANY command, even one
  that changes nothing (measured 2026-11-15: 241 MB, 0.7 s per 45 MP TIFF):
  never add an exiftool command on a TIFF just in case; a clean-up that may
  find nothing waits for a read, as the IFD0 Software/ImageDescription ones do. A grey image on the
  transcoder's ImageMagick route gets `+profile "!icc,*"` (#672): without a
  profile step ImageMagick keeps the codec's EXIF/XMP from djxl's PNG, and a
  master's XMP over 64 KB becomes a broken APP1 that turns every later
  exiftool write into a no-op. Every change of this round was proven byte
  for byte against the code before on real files, with the clock frozen.
- **The recompressor converts colour in Python (v2.31.0-rc2, `FAST_COLOR_CONVERSION`).** An
  `--output-icc` derivative of a master decoded in memory, with no resize or sharpening, is
  converted by `_convert_matrix_shaper` (common) when both profiles pass
  `_matrix_shaper_profile` (colorants + `curv` gamma/identity or `para` types 0/3, no LUT tag,
  curves from black): littleCMS's math curve by curve (cmsgamma.c types 1/4 and their
  inverses), float32, the target curve read from a 2**20 table at sqrt(linear), in chunks of
  65 536 pixels with the buffers allocated once, the tables built once per run and shared by
  every worker (`_colour_transform`), then `make_png_bytes` (common) to cjxl's stdin — no
  ImageMagick, no `conv.png`. Each of those three choices was measured: `pow` per sample,
  tables per file (out of the CPU cache with 24 workers) or another chunk size made the SRGB
  run no faster, or slower, than ImageMagick. Proven against ImageMagick (≤ 1 in 65535) on real
  masters and in-gamut colours; near black, a colour outside the target's gamut converted to a
  pure-gamma target can differ 2 or 3 levels, where ImageMagick's own result also strays from
  the exact computation (`test_out_of_gamut_cube`). Anything else returns None and keeps
  ImageMagick. Never widen what is accepted (table curves, other `para` forms, LUT profiles)
  without the same proof; the PNG a worker holds while it waits for a cjxl slot is budgeted
  (`_FAST_PNG_BYTES_PER_PIXEL`). Since v2.31.0 the ImageMagick route's PNG stays in memory too
  (`png:-` read by `_run_to_memory`, whose `input=` writes the raw pixels first: ImageMagick
  reads its whole input before it writes; the iCCP checks and `_png_without_colour_chunks`
  take the bytes) — no `conv.png` in `TEMP_DIR` — and every derivative run budgets that PNG.
  `_run_to_memory`'s stdout pipe is 1 MB on Windows (`_output_pipe`, `_PIPE_BUFFER`):
  ImageMagick writes a PNG in small pieces, and through the default pipe each piece waited
  for the reading thread, which sleeps while the pipe is empty — a 2048 px derivative's
  13 MB PNG took 2.0 s against 1.0 s for a file, and the resize run was slower than with
  `conv.png` (found after the phase-1 review; djxl writes large blocks and never noticed).
  Never go back to `subprocess.PIPE` there.
- **The encoder never converts colour, resizes or sharpens — by design.** It
  writes the MASTER, and its outputs carry the `jxlphoto-src`/`srcsum` proof
  that the delete gates trust. Derivatives (colour/size/sharpening) come from
  the master via the recompressor/transcoder and never carry that proof. Do
  not add such options to the encoder; see "The encoder writes masters
  only" in `docs/design_notes.md`.
- **The original ICC copy is `jxlphoto-iccprofile:<base64>` in dc:Relation
  (v2.19.0)**, never `jxlphoto-icc:` (that prefix is the page flag
  `jxlphoto-icc:inherited`). Up to v2.18.x it was `ICC:<base64>` appended to
  XMP CreatorTool; every reader goes through `_carried_icc` (token first,
  CreatorTool second — parity-pinned in decoder/transcoder/recompressor), and
  an output written FROM an old file moves it: the encoder strips a carried
  CreatorTool blob, the recompressor's `_legacy_icc_lines` moves it to the
  token. It is in the encoder's `_INTERNAL_RELATION_PREFIXES`; the decoder
  drops it from the TIFF (`CLEANUP_XMP_ICC_MARKER`), the transcoder from
  every JPEG/PNG. An older version cannot read the token — a v2.19.0 'skip'
  master decoded by v2.18.1 comes back with the right pixel numbers but NO
  ICC tag (shown as sRGB; measured 2026-11-02), and a master with its
  profile in the codestream gets djxl's equivalent profile, not the original
  bytes.
- **The Exif box goes first (#561)**, or IrfanView shows no EXIF. Its rule
  (4.76, asked for 40 layouts, T0): in the first 1,024 bytes the first word
  `Exif`, four zero bytes, a TIFF header. So: plain, offset 0, begins at byte
  1,008 at the latest; "before the XMP / the image" was that seen from two
  sides. `_exif_place` (common) is the ONE judge: shown, compressed, behind,
  offset, several, none, unread; the refresh and `--repair-jbrd` ask it.
  `reorder_jxl_boxes` (all three backends) sorts it first with
  `_exif_box_rank` (parity-pinned); the encoder's XMP-block command
  (`_xmp_block_preload_args`, first of its metadata writes) writes the XMP
  before the EXIF, so without that sort every master comes
  out XMP → Exif (v2.17.0–v2.19.0 did). `--refresh-explorer-thumbnails`
  puts it first in existing files, ANY program's (`_put_exif_first`, status
  `REORDERED`; `--explorer-thumbnail keep`: only that). A compressed block is
  unpacked in Python (imagecodecs) and read by ExifTool, which must agree; an offset
  that steps over other bytes than `Exif\0\0` is left alone. The mend changes the
  file's bytes, and `jxlphoto-srcsum` in a TIFF or an export names them: **whoever asks
  "was it made from this JXL?" by `_file_content_id` needs a second question** (the
  pixels, `_is_their_decode`, `_decoded_from`), or a no that keeps the JXL. Every other box keeps its bytes AND its order: never
  `reorder_jxl_boxes` on a file of another program. A thumbnail written in
  front of an EXIF that shows from behind the first image piece (cjxl
  `--compress_boxes=0`) would hide it: the EXIF goes first then too. A file
  with a `jumb` box (C2PA) is left alone.
  Any new path that writes boxes must keep that order: the rule has ONE copy,
  `_ordered_box_parts`, used by `reorder_jxl_boxes` and by the encoder's
  one-pass assembly (`_assemble_from_stub`, #675). The Exif box must
  also be PLAIN (#562): IrfanView cannot read a `brob` (Brotli) box, which
  is cjxl's default for the EXIF/XMP it copies from a JPEG — the transcoder
  passes `_metadata_boxes_flag()` (`--compress_boxes=0` unless
  `COMPRESS_METADATA_BOXES`). The refresh never edits a jbrd container;
  `--repair-jbrd` fixes those (`_relayout_one_jbrd`: plain boxes from cjxl
  run on the rebuilt JPEG, codestream + jbrd byte-identical, same JPEG MD5
  before the swap, new self-hash line in `checksums.md5`).
- **`jxlphoto-origin:<v>` (v2.10.0) names what the FIRST master came from**
  (`tiff8`/`tiff16`, `jpeg`/`png8`/`png16`/`png`,
  `jxl-lossy`/`jxl-lossless`/`jxl`). Written once on a clean input, then only
  carried forward (decoder and derivatives keep it); an input with any other
  `jxlphoto-*` token or a `cjxl d=` record but no origin stays UNKNOWN — never
  guess. Never in a jbrd container. It is in the encoder's
  `_INTERNAL_RELATION_PREFIXES` (else an inherited origin is written twice)
  and must NOT join the decoder's `_is_internal_marker` list or any derivative
  `drop` tuple. The only reader is the recompressor's `--on-regeneration`
  guard: `jpeg`/`jxl`/`jxl-lossy` count as one hidden generation
  (`_hidden_generations`); no delete gate reads the mark itself. An input
  whose marks could not be read (`_read_origin_inputs`: no answer, an error,
  no entry) is named in `_ORIGIN_UNREAD` — run state of the encoder, the
  transcoder and the recompressor, cleared per run, in `_SERVE_FILE_CACHES` —
  and a deleting run keeps it (#753): its output has no origin, and only
  that input could give it one. The transcoder writes ONE
  src/srcsum pair: `_inherited_marker_removal_lines` drops the copied one in
  the same call.
- **`xmpMM:History` (v2.13.0) records which toolkit version wrote each
  output**: one entry per write (`converted`, or `derived` for a
  derivative), appended by `_history_args` (parity-pinned in the four
  backends) inside a metadata call that already exists — never a new
  exiftool spawn, never in a jbrd container or a verbatim copy. Since
  v2.24.0 the encoder's and the recompressor's entries END with the encode
  record (`… | gen=N | cjxl d= e=`, `_history_args(record=)`; `off` writes
  `| no encode record`): that is the record's home, read by
  `_history_record` (parity-pinned) FIRST, then dc:Description / Software
  (files written before; never drop that fallback — it is what the guards
  see on every older archive). `ENCODE_TAG_MODE` only chooses a VISIBLE copy
  (`_visible_record_args`: history = none, the default; comment =
  XMP exif:UserComment; title = dc:Description; software; `xmp` = history).
  Nothing else in the History is read back. The version is `TOOLKIT_VERSION`, identical in
  all five scripts. Since v2.30.0 the `SoftwareAgent` ends with
  ` with libjxl <v>`: every caller passes `codec=` (its own cjxl/djxl command
  name — cjxl for a JXL written, djxl for a decode) and `_history_args` reads
  the version from `_tool_version`'s per-run cache (no process per file;
  omitted when unknown). Write-only like the rest; a new History call site
  passes `codec=` too. The recompressor's cjxl runs with `-x strip=xmp`: its
  carried XMP plus the restamp's `-tagsfromfile -xmp:all` makes exiftool
  ADD the copied list to the carried one for every `+=` in that call,
  doubling the History and `dc:Relation` (#531). Do not remove it. The
  record clean-up (`_strip_encode_params`) takes out only the toolkit's own
  blocks and keeps the rest of a field byte for byte (#697: it re-joined
  every `|` of a caption); a block is a WHOLE `|` segment on both sides
  (`_MACHINE_BLOCK_RE`, A-046: "cjxl d=1 e=7 was my export setting" is a
  caption, never a generation) and a distance is written in fixed notation
  (`_fixed_distance`, A-039; `_DISTANCE_NUM` still reads `1e-05`). The entry
  an encode appends names the distance cjxl really encoded at
  (`_effective_distance`, common, round 125: a lossy distance below the
  installed cjxl's floor -- 0.05 from 0.12, 0.01 before -- is the floor;
  a cjxl whose version cannot be read records the distance asked,
  `_known_distance_floor` None: never a guessed floor in a record, while
  every judgement takes the cautious 0.05, `_min_effective_distance`),
  in the encoder, the recompressor and the transcoder; an older entry of a
  chain is never rewritten. Since
  2.31.1-dev10 the transcoder's lossy JPEG/PNG → JXL ends its entry with the
  record too (A-037); an older one without it (its transcoder History entry
  and `jxlphoto-src`, `_transcoder_unrecorded`) counts as one hidden
  generation in the recompressor, and the record written over it starts above
  it (`_next_record(unrecorded=)`).
- **`OVERWRITE_GUARD` (v2.14.0)** turns off ONLY the "marker names another
  source" refusal (encoder `_foreign_overwrite_reason`, decoder main()
  block + `_decode_output_is_ours`, recompressor
  `_foreign_overwrite_refusals`, transcoder `_foreign_overwrite_filter`'s
  marker branch). Off + `--delete-source` exits 2 in every backend. It
  never relaxes the jbrd/checksum refusals (#557's reconstruction check and
  #558's jbrd-output rule included), the decoder's original-master
  and edited-TIFF refusals, the derivative own-output check or any delete
  gate. The encoder's `--restamp-moved` and the adopt stamp rewrite a
  master only through `_rewrite_master_relation` (temp + reorder +
  integrity + read-back + mtime kept + `_changed_since` + os.replace; the
  Exif box of a master with a maker note is out of the file during ExifTool's
  XMP edit and back byte for byte after it, `_drop_exif_boxes` /
  `_put_boxes_back`, #1122; and every master's Exif boxes are compared byte
  for byte before the replace, `_exif_boxes_of`) and write no History. Every in-place edit that swaps a worked-on copy over the
  original (that one, the thumbnail refresh, `--repair-jbrd`) checks
  `_changed_since` (parity-pinned) right before the swap (#559), like the
  in-place recompression checks `_source_changed_since_read`. **And every one
  of them flushes the new file first** (`_flush_to_disk`, round 128, #1115; a
  new in-place rewrite joins `_IN_PLACE` of
  `tests/test_crossfix_r128_flush_in_place.py`): what replaces the only copy
  is on the disk, not in the cache; a flush that fails keeps the original;
  a group flushes every page before its first swap; the repairs flush before
  their `checksums.md5` lines.
- **Explorer thumbnail box (v2.16.0, `EXPLORER_THUMBNAIL`)**: a 768 px sRGB
  JPEG in an ISO BMFF `uuid` box (UUID `4e0b4016-f51c-473d-9669-bc35aebe3c16`,
  payload `jxlphoto-thumbnail:v1:<bytes>:<fnv>\n` + JPEG) placed before the
  codestream, for jxl-thumb 0.2.0+. `auto` = every output when jxl-thumb is
  the registered `.jxl` handler (`_jxl_thumb_installed`, overridable with
  `JXLPHOTO_JXL_THUMB=1/0`; the suite and the battery pin it to 0), lossless
  only otherwise. NEVER in the EXIF: a 768 px JPEG does not
  fit a JPEG's 64 KB EXIF segment and `djxl x.jxl y.jpg`, which copies the
  EXIF, then fails ("Bogus marker length") — the battery caught it. The
  fingerprint (codestream length + FNV-1a 64 of its first 64 KiB; jxlc, or
  jxlp payloads without their 4-byte index) must stay byte-identical to
  jxl-thumb's `ReadThumbnailBox`. djxl is called WITHOUT `--color_space` for
  the thumbnail (with it, a lossless file is converted while `--icc_out`
  still names the original profile). The full-size decode never touches
  the disk (#671: a 272 MB PAM per 45 MP output in TEMP_DIR set the pace
  of a whole rebuild on a slow SSD): djxl writes the PAM to stdout, read
  into memory by `_run_to_memory`, and magick reads the samples RAW from
  stdin (`_pam_raw_input`, `-size WxH -depth N -endian MSB rgb:-` then
  `+size +depth +endian`, or `-depth 16` stays in force and the JPEG
  changes). Never hand magick a PAM/PNG/MIFF on stdin: it copies such an
  input to a temp file first (measured), raw samples it does not. magick
  starts after djxl has EXITED — djxl writes `--icc_out` after the image.
  A PAM raw samples cannot carry (a 12-bit MAXVAL) goes through
  `thumb.pam`, the old route. The refresh
  (`--refresh-explorer-thumbnails`) restores each file's mtime: the
  encoder's sync compares it with the TIFF's. Helpers parity-pinned
  (encoder + recompressor). **Since rc5 (V2, the owner's yes) the thumbnail
  is made from pixels the script already holds** where it has them: the
  encoder's TIFF page before cjxl, in the page's own profile (`icc_bytes`,
  the real one even when the PNG goes without it), and the recompressor's
  Python colour conversion (`_MEMORY_THUMB`, keyed by the source) —
  `_thumbnail_from_array` (raw samples on magick's stdin in the array's own
  byte order, `_array_raw_input`), through the decode route's own command
  (`_thumbnail_jpeg`, one copy). Proven against the decode on 73 real outputs
  (identical wherever the TIFF has a profile). Any failure falls back to the
  decode of the finished file, as before.
- **A split's group id hashes its page set (#303)**, so a TIFF re-encoded
  with FEWER pages would leave the old pages under the old id (#551). A
  thumbnail page the encoder LEAVES OUT (`THUMBNAIL_DROP_SOFTWARE`,
  `exclude`) is not in that set and gets no JXL: since 2.31.1-dev9 (A-026,
  decision #17) the main page's JXL carries `jxlphoto-droppedpage:<index>:
  <W>x<H>:<bits>:<samples>:<SubfileType>` (`_record_dropped_pages` at
  planning — a grey or RGB page that is not JPEG-compressed only
  (`_JPEG_COMPRESSIONS`), never the decoder's own JPEG preview — YCbCr for a
  colour image, MINISBLACK for a grey one —, or a decoded TIFF archived again
  names a page its original never had; `_INTERNAL_RELATION_PREFIXES`; never a name starting
  `jxlphoto-thumb`, which marks a thumbnail JXL) and the decoder rebuilds that
  page from the main image (`_rebuild_dropped_pages`: the preview's resize
  and its conversion to sRGB — Capture One's own thumbnail page is sRGB
  without a profile, measured; never the main image's numbers untagged —
  no ICC, at its index, after the main page when the index is not free, a
  WARNING and no page when grey/colour differ or the record is larger than
  the main image; such a TIFF has two pages, so it gets no JPEG preview). The JXL count, `jxlphoto-pages`
  and the `>Round-trip verified page` lines do not change (photo-backup). After a
  run, `_clean_stale_split_pages` removes a leftover THUMBNAIL page of a TIFF
  the run rewrote completely (same `jxlphoto-src`, a group id the new pages do
  not carry, the TIFF still on disk) and only reports a leftover REAL page —
  never delete one. Derivative runs of the recompressor skip `jxlphoto-thumb`
  pages (#552) and a camera's UNFLAGGED thumbnail page (#642:
  `_is_camera_thumbnail_page`, parity-pinned with the transcoder — a page
  other than the first, at most 160 px; the encoder keeps archiving it as a
  real page so the TIFF comes back whole, do not reclassify it there: the
  decoder restores every thumbnail as SubfileType 1 and `exclude` would drop
  it) and a scanner's IR mask page (#730: `jxlphoto-subfiletype` & 4,
  `_is_mask_page`); a plain recompression keeps them so the split stays complete.
  So does the transcoder's resized/sharpened/colour-converted JXL -> JPEG/PNG
  (`_skip_thumbnail_pages`, #555; no marker read on a dry run).
- **No program is ever ended by its number** (3.0.0-dev7, `_end_process_tree`,
  common; `_kill_process_tree` in the wizard, `end_tree` in `tests/_script_host.py`).
  Windows gives the number of a process that ended to the next one, and `taskkill /T`
  goes by numbers: a Ctrl+C pressed twice, or a test, could end a stranger's program.
  Each process is held by a handle, asked for its parent and its beginning through
  that handle, and ended through it; the parent first, so it starts no more. A test
  reads the sources for `taskkill` and `os.kill`.
- **Each manifest entry runs as a SEPARATE child process.** A child's own safety
  checks (`_abort_on_duplicate_outputs`, the output-vs-input collision guard)
  can therefore never see a problem that spans two entries — those guards have
  to live in the wrapper. Two v1.8.1 bugs came from exactly this blind spot.
  Each row's options (`_row_effs`) are COPIES of the run's: a question that
  changes the run's options (`_confirm_lossy_delete_skipped`) is followed by
  making them again (#712). A file Source's tree is its folder in
  `_manifest_needs_collision_scan` (#715); a mode-2 Destination inside its
  folder Source is in place when the recompressor's plan says so
  (`_folder_row_replaces_files`, #723); a missing Source is that row's error,
  the others run (#724), and so is a row whose child exits 2 (the owner's
  call, 2.31.1-dev8, #831: only -1 and 130 stop the list; the known exit-2
  rows are refused before the first one — `_manifest_step_output_folder_names`
  in every direction with a folder name, `_gate_manifest_mode2_onto_source`);
  a cancelled row of an unattended manifest is no
  success (#723). A row's mode-7 subfolder derived from its Sources is the
  run's (`_manifest_derived_subfolder`, read by `_row_effective_options`),
  never written into `mode_config` (#830). "Does this JXL → JXL run replace its sources in place?" has
  ONE answer for the direct run, a repeat and a preset:
  `_jxl_run_replaces_in_place` — the wizard's in-place confirmation, the
  unattended refusal and the child's `--delete-confirm-off` (`_policy_delete`,
  through `_recompress_entry_in_place`) must never disagree; modes 3–7 ask the
  recompressor's plan with a probe name in BOTH helpers
  (`_recompressor_plan_maps_onto_itself`, #759: mode 5 run AT
  `JXL_recompressed`, mode 6 at `<marker>\16B_JXL_small`), under the run's
  marker (`_mode_config_with_marker`) and its expert flags (rc6's review M1:
  the flag went out for a mode-2 run whose confirmation was keyed on modes
  0/8, and nobody was asked). A manifest decides each row's answer ONCE,
  before its confirmation, and hands it to the row's command
  (`_in_place_planned`): read again at build time, the disk showed the JXLs an
  earlier row had just written (second review S1).
- **`--delete-source` works in every mode** (since v2.0.0). Every delete path is gated
  by an integrity check plus (for JPEG recovery) `djxl --reconstruct_jpeg` or a
  same-run MD5 match. A move out of staging tries `os.rename` first (one
  volume: nothing to compare); a rename that fails is a copy to another
  volume, compared with the staged file (size + MD5) before either goes — in
  a deleting run ALWAYS (#749), in any other run unless the script's
  `VERIFY_STAGING_COPY` (overlay-able, not a safety setting: the owner's
  decision #12) is off. The volume serial number decides nothing (`_same_volume`
  is gone: `\\localhost\C$` has the same one, A-019). After the copy the final
  name is checked again with the caller's checker (`changed=`: the encoder,
  transcoder and recompressor pass `_output_changed_since_planned`, the
  decoder `_judged_change_reason`), it is taken with `_rename_into_place`
  (`os.rename` when the output was not there as the move began: a file that
  appeared meanwhile is never replaced, A-018), and
  only then is the staged copy removed (`_promote_from_staging`). Keep those gates fail-CLOSED: an unverifiable output must
  block deletion, never be waved through. The encoder's pixel checks
  (`VERIFY_ROUNDTRIP`, 74 % of a deleting run) are started up front in a pool of
  the run's memory-capped worker count (`_delete_sources`, v2.31.0) — only for
  the sources the cheap gates before them do not already keep
  (`_check_worth_starting`: pages settled, nothing left out, the provenance of
  a skipped output, read first by `_skipped_archive_proof_of`) — and the
  gate's loop (`_delete_checked_sources`) reads each result where it called the
  check: same order of checks, same lines; a source's check still comes before
  its own delete. A check that raises keeps its own source ("the check itself
  failed") and the loop goes on judging the others.
- **A path is absent, present or cannot be looked at (`_path_state`, round
  122, 2.31.1-dev23).** `os.path.exists` (and `Path.exists` from 3.14 on)
  says False on ANY error, so a file held or denied read as "not there" and
  a guard waved its overwrite through. Every function that decides to
  write over, swap, skip or delete asks `_path_state` (common:
  `_PATH_ABSENT`/`_PATH_PRESENT`/`_PATH_UNREADABLE` in each backend, private
  names: the settings doc test reads the public ones as settings) and
  treats "unreadable" as the file's error or a KEEP, never as absent;
  `tests/test_crossfix_r122_counters_residues.py` lists those functions
  (`_DECIDERS`) and refuses an `.exists()` in them — a new decider goes in
  that list. A temp of the run's own is removed with
  `unlink(missing_ok=True)`, not `exists()` first. A staged output gone
  when its folder leaves staging is an ERROR (`STAGING FILE MISSING`,
  #978), counted like a failed move.
- **A PNG's chunks ride as tokens (round 123, U-16, the owner's D-4).** A
  PNG → JXL writes `jxlphoto-pngchunks:d<bits>c<type>:<types>` and one
  `jxlphoto-pngchunk:<type>:<base64>` per colour chunk (sRGB, gAMA, cHRM,
  cICP) and per chunk a JXL has no place for (pHYs, tIME, sBIT, bKGD, a
  text chunk that is not EXIF/XMP) up to `_PNG_TOKEN_BUDGET` (4096) bytes
  (`_png_chunk_plan`, the transcoder's `_PNG_CHUNK_POLICY`); a faithful PNG
  export puts them back and drops djxl's colour chunks the PNG did not have
  (`_restore_png_chunks`, right after `_drop_djxl_png_profiles`, before
  `_copy_metadata`); the verifier compares both ways (common,
  `_png_chunk_round_trip_problems`) and the 16-bit PNG export's delete gate
  keeps a JXL whose chunks did not all come back. Dropped from every other
  export, every derivative, the decoder's TIFF and the encoder's master;
  carried by a recompressor re-encode.
- **The tag box (round 123, U-17, the owner's D-9 b).** A TIFF page's
  private tags over `PRIVATE_TAG_MAX_BYTES` (4 KB) and its Photoshop block
  (34377) over 4 KB ride in ONE `uuid` box of the master (`TAGBOX_UUID`,
  payload `jxlphoto-tifftags:v1:<sha256>\n` + records code/type/order/bytes,
  `_tagbox_bytes`/`_tagbox_records`, common), up to
  `PRIVATE_TAG_BOX_MAX_BYTES` (64 MiB) each (`_boxed_tiff_tags`; never
  33723, layers 37724, pointers, `_PRIVATE_TAG_SKIP`; none of the private
  tags when one is over the box limit). Written on the stub (or after the
  fallback's reorder) and checked after the integrity check
  (`_tagbox_problem`); the encoder's gate keeps the TIFF when the box is
  missing, unreadable or differs (`_tag_box_keep_reason`), the decoder writes
  the records back (`_tagbox_tifftags`, a bad box = the group's error) and
  keeps a JXL whose TIFF lacks them (`_tag_box_not_in_tiff`). The verifier
  merges the box into the tifftag comparison (unit `tag box`; two copies of
  one code = `changed`); `_carry_source_boxes` keeps it on a re-encode and
  drops it for a derivative (`_DERIVED_TOKENS_MAY_CHANGE`'s
  `if_lost_tag_box`: only the box's tags may go). A-030's 33723 token is
  taken out of a Photoshop block only when the box cannot carry it.
  **The box's mark (after the round's check, B-1/M-1/M-2):** the encoder
  writes `jxlphoto-tagbox:<sha256 of the records>` (`TAGBOX_PREFIX`,
  `_tagbox_mark`) with the box, in `_INTERNAL_RELATION_PREFIXES`; the
  decoder's `_is_internal_marker`, every derivative's and every export's drop
  list take it out. Box and mark must agree (`_tagbox_state`: none of either,
  or ONE valid mark equal to the box's digest), read by EVERY gate that
  decodes, replaces, recompresses or deletes: `_tagbox_mark_problem` (the
  encoder after its integrity check and in `_tag_box_keep_reason`; the
  decoder's `_tagbox_why`, from this run's marker batch), the recompressor's
  `_tagbox_carry_problem` + mark after the last change, in
  `_replace_in_place` and `_gate_cheap_checks`, the transcoder's
  `_lossy_decode_keep_reason` (a 16-bit PNG never deletes a master with a
  box or mark at all), the verifier (group `tag box`, `src/dst mark`). A
  new reader of the box asks `_tagbox_state` too. The decoder compares the
  box with the TIFF page the JXL was WRITTEN into (`_tagbox_file_page`, N-5),
  never any page. `exiftool -all=` removes box AND mark: nothing of the tags
  is left in such a JXL; the encoder's overwrite guard and gate keep its TIFF.
- **The lossy PSNR floor goes by the distance (round 123, U-30, the owner's
  D-7).** `_LOSSY_PSNR_FLOORS` (common, ONE table): 32 dB up to d=0.1, 25 up
  to 0.25, 22 up to 0.5, 20 up to 1.0 and above; `_lossy_psnr_floor(g, d)`
  never goes below `VERIFY_LOSSY_MIN_PSNR`. The encoder's
  `_verify_roundtrip_page` (unless a `min_psnr` is passed: the adopt scan's
  `ADOPT_MIN_PSNR`) and the recompressor's `_verify_roundtrip_jxl` read it;
  the transcoder keeps the setting alone, 18 dB above distance 1
  (`_FAR_FLOOR`, #1132). **The worst part** (round 130, #1131):
  `_pixel_stats` gives the worst 64 x 64 tile too, `_wrong_part` its floors
  (`_LOSSY_TILE_FLOORS`: 23 dB up to 0.1, 21 up to 0.25, none above: honest
  hard detail and damage overlap there). Never with `min_psnr` (adopt, R6 of
  `_decode_over_master_why`, where a "no" lets a file go over its master).
- **"Cannot tell" is not "no marker" (#563).** `_read_source_markers_batch`
  (parity-pinned in the four backends) marks a file whose batch failed,
  stalled or returned no entry with `unread: True`; its src/srcsum stay None.
  So does an entry whose XMP ExifTool could not parse (#780: it came back
  "answered, no marker"); every reader names such an answer with ONE helper,
  `_exiftool_unreadable` (common; a "[minor]" message never counts — the
  word at the START of the message only, `_EXIFTOOL_MINOR` —, nor a
  PNG or JPEG cut in its image data: "Truncated PNG image", "JPEG format
  error" — a damaged export is replaced with a warning under `--overwrite`;
  "Corrupted PNG image", a PNG cut in a metadata chunk, does count). A tool's
  stderr is judged only through `_without_paths(text, <the command's paths>)`
  (A-1, 2.31.1-dev11): ExifTool writes a path with "/", and a file or folder
  named "truncated scan" was the message — the file name is never judged.
  A reader that asks ExifTool for a file's warnings asks `-G4 -Warning` and
  reads the entry through `_plain_entry`: `-Warning` alone is the FIRST
  warning only, and a harmless one of the EXIF hid the XMP's.
  Every overwrite guard refuses an unread output while `OVERWRITE_GUARD` is
  on (warning when off) and the strict guards name the cause; the delete
  gates already fail closed on it. A new consumer of that reader must not
  read an unread file as a legacy markerless archive.
- **Planning-time batch reads run on ONE engine (refactor F7):**
  `_exiftool_batch` (common) does the chunks of 400, the argfile,
  `EXIFTOOL_BATCH_TIMEOUT`/`EXIFTOOL_BATCH_STALL` (#537) and the progress
  ticks (#566: without them a slow disk makes the wrapper stop the child as
  hung). Each reader keeps its rules in callbacks run where its code ran
  (`on_data` inside the same try, `on_no_output`, `on_error`, `on_done`;
  `strict=True` when a non-zero exit with output still counts as unread;
  `progress=False` for a reader with its own progress lines). A new batch
  reader uses it: `tests/test_batch_stall.py` fails on one that loops on
  its own. `python tools/batch_equivalence.py <old rev> <new rev|WORKTREE>`
  runs every reader old against new on the same fake exiftool answers.
  The engine asks `-G4 -Warning -Error` in every head (`_batch_head`, #780;
  `-G4` for ALL of a file's warnings, `_plain_entry` gives the plain tag
  names back) and
  hands `on_data` an entry that is not an answer (`_batch_entry_unreadable`:
  an Error, or a warning `_exiftool_unreadable` knows) reduced to its
  SourceFile and an Error; each reader writes ITS "cannot tell" for it
  (`unread`, False, `complete=False`, `_mpg_marker_failures`) and none reads
  Warning or Error as data.
  Since #676 the engine hands exiftool a metadata STUB of each JXL container
  (`_batch_on_stubs`: every box but the Explorer thumbnail, the codestream cut
  to its first bytes, in a `jxlstub_` folder of `TEMP_DIR`, named by index)
  and maps the answers back — exiftool reads the WHOLE file for any question,
  `-fast` or not. Anything less than a clean answer for every stub re-reads
  that chunk from the files; a bare codestream is read itself. A reader needs
  nothing for it; `tests/test_planning_stubs.py` compares the ten readers,
  stub against file, on real files.
- **Per-file exiftool calls use `EXIFTOOL_TIMEOUT`** (each script defines it
  as its codec timeout), never a literal: a 60/120 s limit turned twelve good
  45 MP files into errors under a 17-worker load on 2026-10-06. Only the
  planning-time `*_batch` reads keep their per-batch limit.
  `tests/test_exiftool_timeouts.py` scans every call.
- **A file's exiftool commands share ONE process (v2.30.0, refactor F6).**
  `_exiftool_commands` (common) runs them with `-execute` in between, each
  with its own status, stdout and stderr (`-echo3`/`-echo4 ${status}`
  markers; a missing marker = status -1, fail closed), when
  `_exiftool_batch_ok`: the script's OWN `_run_exiftool_argfile` and
  `_run_captured` are in place (a test double sees every command alone, as
  before) and exiftool reports each status (12.15+, probed once per run in
  `_EXIFTOOL_BATCH`; conftest clears it per test). Otherwise one process per
  command, exactly as before. The encoder's writes after cjxl go through
  `_run_exiftool_writes` (the first failure raises its old message), on a
  STUB of cjxl's output since #675 (`_write_metadata_stub`;
  `_retarget_exiftool_writes` copies each argfile with the stub's path in
  place of the output's — never edits one, None when that path is not there
  exactly once); `_assemble_from_stub` then writes the master ONCE (boxes,
  thumbnail box, codestream) instead of seven rewrites, and any failure of
  that route falls back to the old steps on the untouched file; its
  reads in `build_metadata_injection_args` are prefetched
  (`_prefetch_exiftool_reads`: answered only for the EXACT same arguments,
  read-only commands only — never an `-o` extraction, which fails when run
  twice); the decoder's `copy_metadata` is two batches and a failure never
  stops the next (`stop_at_failure=False`). A new exiftool call on those
  paths joins the list; a command that must stay apart from another (the XMP
  block before the edits, `-wm cg`, a clear before a `+=`) stays a separate
  COMMAND, which no longer costs a process. **The decoder rewrites the TIFF
  ONCE (v2.31.0):** ExifTool rewrites the whole TIFF for any command that
  writes, so the JXL's XMP block goes into a small file of its own first
  (`-o <tmp>.xmp -tagsfromfile <jxl> -XMP`, byte for byte; a `%` path: the
  file `_xmp_block_args` read), the XMP edits (the dc:Relation all-`=` lines
  of `_collapse_list_reset`, provenance, pixel sum, History, the orientation's
  XMP line) are made THERE, and ONE command writes the EXIF, `-XMP<=` the
  edited block and the IPTC into the TIFF. Never move an XMP edit into the
  TIFF's command while it writes the block: the block wins and the edit is
  ignored. A `%` in the temp folder (ExifTool expands it in the names of `-o`
  and `<=`): every backend REFUSES such a folder at the start of a run and of
  a serve process (`_percent_temp_problem`, the effective folder — TEMP_DIR,
  else the system's; the owner's call, 2026-11-21: some steps failed file by
  file there and the encoder silently kept only the XMP fields ExifTool can
  write). `copy_metadata` keeps the old route for a direct call: the block
  straight from a plain-named JXL into the TIFF, the edits in a second
  command (`direct_block`). The batch
  ends with a read of the TIFF's dc:Relation, and the copy fails unless
  this run's `jxlphoto-src` is there (Fable's review: a block file ExifTool
  could not open gave a TIFF with the EXIF only and an OK). The
  dc:Relation the edits decide from is the JXL's own (read
  before). There is no Software/ImageDescription clean-up any more (#962,
  round 119: it removed the original's own values); the EXIF block was
  patched into the TIFF in Python BEFORE this batch (see the decoder's
  entry in "Active scripts"). The encoder's PNG for cjxl is
  zlib level 0 (B2: 16-bit photo data barely compresses; 6.55 s → 0.40 s of
  Python per 43 MP file). Peak Python memory per pixel is the same for an
  RGB page and ~1.3–2.9 B/px higher for a 16-bit page of 4 channels (RGB+IR,
  RGBA), where the level-1 PNG used to shrink; `_PYTHON_BYTES_PER_PIXEL`
  budgets per channel (review V5).
- **ExifTool kept open (`EXIFTOOL_STAY_OPEN`, v2.31.0).** On Windows every
  per-file ExifTool command goes to an ExifTool started once with
  `-stay_open True -@ -` (~15 ms a command against ~200 ms for a fresh
  process, measured 2026-11-21): `_exiftool_via_server` (common), used by
  `_run_exiftool_argfile` (after the prefetch lookup), `_exiftool_commands`,
  `_prefetch_exiftool_reads` and `_run_exiftool_file` (the encoder's two
  argfile calls; `binary` keeps a `-b` answer as bytes). Each script has its
  own pool (`_EXIFTOOL_POOL = _common._ExiftoolPool()`, state of the script;
  the transcoder and the recompressor have `_EXIFTOOL_BATCH` for it): a thread
  takes a process for one call and gives it back; processes are told apart by
  ExifTool command AND working directory; idle ones are kept up to the most
  ever busy (at least 4, at most 8: ~50 MB each after a big TIFF, outside the
  memory budget), the most recently used taken first; one idle for 120 s is
  closed at the next call, one is replaced after 1000 commands, all close at
  exit. Its rules: used only when `_exiftool_batch_ok` and the script's
  `subprocess` (module, `run`, `Popen`) is the real one (a test double of a
  runner or of subprocess turns it off, so the double sees every command as
  before); ONE command at a time (two in the pipe could deadlock: a long one
  fills stdin while the answer to the one before fills stdout); the answer is
  read in the calling thread with PeekNamedPipe, each byte looked at about
  once (`_AnswerScan`: searching from the start after each 4 KB read made a
  32 MB answer quadratic) and the deadline checked every round
  (`_spawn_exiftool_server` is the only new subprocess owner,
  `tests/test_subprocess_capture.py`); a timeout kills the process and raises
  `subprocess.TimeoutExpired`; a command written to it that it ended without
  answering gets status -1 and is NEVER sent again (a write could run twice,
  even one it may have died just before reading), one that could not be
  written at all goes once to a fresh process. ExifTool does not end when its
  stdin closes (measured), so every process is in a Windows Job Object of its
  own (kill on close; `kill()` ends the whole job, so a launcher's child — an
  old PAR-packed exiftool.exe, a Chocolatey shim — goes too): it never
  outlives Python, however Python ends. No Job Object = no kept-open process
  (the old path). The planning-time batch reads (their stall rule) and the
  `-ver` probe stay processes of their own (a probe on the kept-open process
  would wait the whole timeout for an ExifTool without `-echo4`).
  **A command that changes how LATER commands write or read XMP never goes
  there** (`_taints_xmp_prefixes`): (1) a command that writes XMP fields
  copied from a file (a field copy `-xmp:all`/`-all:all`/`-xmp-<ns>:…`, or
  `_exiftool_source`'s MIE dump): afterwards ExifTool writes some namespaces
  with ITS prefix (measured: Google's container item `GItem:` where the file
  and a fresh process keep `Item:`); (2) a struct write other than
  xmpMM:History (`_STRUCT_WRITE`): afterwards that struct's flattened tags
  are named differently (`Thumbnails={...}`, then `ThumbnailWidth` read back
  EMPTY with status 0 — Fable's review). The History append, then the
  `HistoryParameters` reads the scripts make, answer as a fresh process does
  (`test_the_history_append_then_its_reads_match_a_fresh_process`): a new
  struct write or a new read of a flattened struct tag needs the same proof.
  Such a command — or a batch holding one — runs in a process of its own,
  exactly as before v2.31.0. Each command ends with `-execute<N>`: ExifTool
  answers `{ready<N>}`, so a command it refused BEFORE running it (an option
  that took the `-echo3` line as its value) is a complete answer at once —
  status -1, its own words — and that process is retired, instead of a wait
  of the whole timeout. **"Error opening file" is a failure**
  (`_unread_source_failed`, every entry point): ExifTool answers a
  `-TAG<=FILE` that exists but cannot be opened (held by an antivirus) with
  that line and exit status 0 when the command wrote anything else, and the
  output then lacks all that file held. So is "Invalid XMP data" (or
  "Warning: Invalid ... data for") on such a command (#782): the file opened
  and was refused, nothing written. Not closed: an ExifTool that runs as
  a launcher could start its child before `_put_in_job` (none here; 13.59
  has no child process). `tests/test_exiftool_stay_open.py`.
- **Serve mode (`--serve`, v2.31.0; encoder, decoder, transcoder).** For a
  program that converts many files one call at a time (photo-backup since its
  v0.14.0-rc7: JP-23 in "photo-backup depends on this repo" lists what it
  relies on — a change there goes through photo-backup first). The
  script's `__main__` calls `_common._serve(_G, main, argv)` instead of
  `main()` when the command line has `--serve` (`main()` itself refuses the
  flag): one JSON job per stdin line (`id`, `input`, `output`: absolute paths
  only — an empty string was the process's working folder), each run as
  `main()` with `sys.argv` = input, output and the serve line's options, one
  JSON answer per job (`exit`, `outputs` new in the folder, `error` = the
  FIRST two ERROR lines the job logged, the cause, as photo-backup reads a
  single call's output; else the first two lines it PRINTED that start with
  "ERROR" — the transcoder's refusals of a command line are print()s
  (`_PrintedErrors`, A-120, also logged); else the last line it printed on
  stderr), a
  presentation line first and an end line at EOF. What a job prints on stderr
  (argparse's usage from a check `main()` makes itself, tifffile's warnings
  through `logging.lastResort`) is caught (`redirect_stderr`) and copied into
  the log: one usage text per job filled an unread stderr pipe and stopped
  the process. The abort latch of the job before is reset (`_reset_abort`).
  Its rules: refused before the first job (`_serve_refusal`, the script's own
  parse plus the EFFECTIVE `DELETE_SOURCE`/`DELETE_SKIPPED`): any delete, a
  confirmation switch, `--clean-staging`, `--help`/`--version`, and each
  script's maintenance modes (`_SERVE_REFUSED`; the encoder's
  `--provenance adopt` in common), and the settings a script lists in
  `_SERVE_REFUSED_SETTINGS` (the transcoder's `AUTO_REPAIR_JBRD`, with
  `--auto-repair-jbrd` in its `_SERVE_REFUSED`, decision #14); stdin and stdout become the channels and
  fds 0/1 point at NUL (nothing printed can corrupt an answer or fill a pipe
  nobody reads); ONE log for all jobs (`_SERVE_LOG`: `setup_logger` hands it
  back); every per-file cache keyed by path/size/date is emptied before each
  job (`_SERVE_FILE_CACHES`, and run state a run clears only at its end, the
  `_planned_outputs`), so **a new module-level container that remembers files
  across runs goes in that tuple** (`test_a_job_leaves_no_state_for_the_next`:
  job B after job A and after job C must leave every data global of the
  script and of common the same, scalars included, in all three scripts);
  an unexpected exception is answered and ENDS the process (state may be
  half done); on Windows the process puts itself in a kill-on-close Job
  Object, so its cjxl/djxl/ExifTool die with it. The wizard never sends it:
  `NOT_OFFERED`, and `_expert_flags_problem` refuses it. `tests/test_serve.py`
  (subprocesses: the loop moves fds 0 and 1).
- **Ctrl+C (#702, rc5).** While a backend's pool runs, the first Ctrl+C
  sets the run's own flag `_ctrl_c_seen` and latches the abort switch
  (`_ctrl_c_finishes_the_run`: a SIGINT handler in the main thread, no lock —
  that thread may hold `_abort_lock`): no NEW file starts, the ones in
  progress finish — an in-place replacement in progress completes its swap
  (the owner's decision #16) —, no source is deleted after it (every delete
  gate asks `_interrupted` per source, the recompressor's too), the summary is printed, and `main()`
  ends with KeyboardInterrupt after it (`_end_if_interrupted`), which
  `__main__` turns into exit 130; a serve process ends with 130 without
  answering that job, as before. A second Ctrl+C raises at once, also after
  another abort (a full disk). The handler's entry clears the flag. A press
  during a planning stops at once, as before: the transcoder enters the
  handler in `main()` UNARMED (`armed=False`), before its commands' planning,
  and their own `_reset_abort` arms it (`_ctrl_c_handler_active`; it also
  keeps a press already latched). A new pool and a new delete gate go inside
  that block, and a gate asks `_interrupted` at each source and again right
  before its delete — and, right before the delete too, checks that the file
  it judged is still that file (the source as this run read it, the output as
  this run wrote it: R3, A-014/A-015; a group's pages all before its first
  unlink). The recompressor's gate runs inside it too, its first
  pass asks `_interrupted` before each costly check, and a group's deletes in
  the recompressor and the decoder run under `_run_with_ctrl_c_held` (common;
  #751, #762: a press waits until the group is done, then the run's handler
  acts). The encoder's planning pools cancel their queued work on the way out
  (#761). The suite's conftest clears the latch and the flag after
  every test. Since 2.31.1-dev2 (C4) every tool is started in a process
  group of its own (`_OWN_GROUP`, `CREATE_NEW_PROCESS_GROUP`: Windows starts
  it with Ctrl+C disabled; ExifTool, which dies of the press all the same,
  also in a hidden console of its own, `_OWN_CONSOLE` = `+ CREATE_NO_WINDOW`,
  chosen by `_own_group_for`) and is one of the script's `_LIVE_CHILDREN`
  (`_tracked_child`); a press that stops at once kills them
  (`_kill_live_children`: from the #702 handler's second press and from
  `_ctrl_c_stops_children`, the handler each backend's `__main__`
  installs); it also latches the script's `_STOP_TOOLS` (A-092, 2.31.1-dev11):
  after it no tool starts — `_run_captured`, `_run_to_memory` and the
  kept-open ExifTool raise OSError first (`_tools_stopped`) — so a worker
  that was between two tools does not start the next one; the entry of
  `_ctrl_c_finishes_the_run` and conftest empty it. A new owner of a subprocess passes `**_own_group_for(cmd)` and
  tracks its child; never start the BACKEND that way (the wizard's
  `_stream_child`: it must hear the press; it lets the backend end by
  itself, `_CHILD_STOP_GRACE` after a second press, and polls every 0.2 s:
  presses that come while the main thread waits reach Python's handler as
  one). `_run_captured` calls `subprocess.run` only for a test's stand-in.
  A test of a console Ctrl+C runs in a console of its own
  (`CREATE_NO_WINDOW`) and first calls `SetConsoleCtrlHandler(None, 0)`: the
  'ignore' is inherited (`tests/test_ctrl_c_console.py`); it waits for its
  worker threads with a flag, never `Thread.join` (a join a
  KeyboardInterrupt cuts leaves `is_alive()` False, CPython 3.12). **The
  main thread never waits for tools in one long wait:** `_as_completed` /
  `_future_result` (common, waits of `_WAIT_TICK` = 0.25 s) and
  `_run_captured`'s own wait — on Windows Python runs the SIGINT handler only
  when the main thread runs Python, and the presses that come during one
  long wait (`concurrent.futures.as_completed`, `wait`, `result`, a pool's
  `map`, `Popen.wait`) arrive as ONE call when it returns: a second press did
  not stop a run, and a file could start after the first (measured
  2026-11-27, Python 3.12 and 3.13). A new pool is waited for with them
  (`tests/test_ctrl_c_console.py` pins it: no `as_completed` and no `.map`
  in the four backends). `_as_completed` is one done-callback per future
  and a queue read in `_WAIT_TICK` steps — never `concurrent.futures.wait`
  in a loop: it walks every pending future at each wake-up, and a re-run of
  20 000 up-to-date files took 126 s instead of 8 (`tests/test_wait_ticks.py`
  counts the work). A pool waited for outside `_ctrl_c_finishes_the_run` (a
  planning, a maintenance mode) cancels its queued work when the loop is left
  (`shutdown(wait=False, cancel_futures=True)`, #761) — `_as_completed` does
  not do it, a pool's `map` did.
- **A version probe that does not answer is not "an old cjxl" (#694).**
  `_tool_version` tries twice (`_VERSION_PROBE_TIMEOUTS`, 10 then 60 s) and a
  run whose cjxl version stays unknown warns once (`_warn_if_version_unknown`,
  naming #669 and #670): the 0.13 flags (`_jpeg_archive_flags`,
  `_keep_alpha_flags`) are left out then.
- **The failed files again at the end (v2.31.0).** Without `--summary-json`,
  each `emit_summary_json` calls `_log_failure_recap` (common): `Errors (N):`
  and the first ten `  -> name: reason` at WARNING. Never ERROR: each failure
  already logged its ERROR line and photo-backup's `_JXLPHOTO_ERROR` counts
  the lines that START with ERROR. The transcoder's `main()` resets its
  `_run_summary` first (`record_summary()`), or a serve job could repeat the
  failures of the job before it.
- **A tool's error text goes through `_stderr_tail` (#688, v2.31.0-rc4).**
  One line: the lines that say something (not libjxl's banner, progress or
  speed, `_STDERR_NOISE`), whole, joined by ` | `, the last ones that fit in
  `_STDERR_LIMIT` (400); a line that does not fit keeps its start and its end
  (`_cut_middle`). A message that quotes what a tool printed uses it — never
  `stderr[:N]` or `[-N:]` again: the cut fell inside a sentence or quoted only
  cjxl's banner, and the cause went to the next log lines, which carry no time
  and do not start with ERROR (photo-backup reads the lines that do; the serve
  answer's `error` and `--summary-json` carry the same text, and the recap at
  the end shortens it in the middle to 300 characters, `_cut_middle`).
- **A TMP of 261 characters or more (#689, JP-24, v2.31.0-rc4).** On Windows a
  process whose TMP (its TEMP only when TMP is not set at all: an empty TMP
  is taken) is 261 UTF-16 units or longer hangs inside `GetTempPathW`, the
  call that hands out the temp folder — and starting ANY program makes it
  (measured: Python starting `cmd` or `djxl --version`; 260 runs; a child
  GIVEN such a TMP by a normal parent runs). `_long_temp_problem` (common) is
  checked right after `parse_args` in every backend's `main()`, in
  `_serve_refusal` and in the wizard's `_main()`, before the first child: a new
  entry point that starts a program, or calls anything that asks Windows for
  its temp folder, checks it first. Python's `tempfile` reads the variables
  itself and does not hang. `TEMP_DIR` is not concerned (never put in a
  child's environment).
- **EXIF is copied by VALUE (#684, v2.31.0):** every `-tagsfromfile ...
  -exif:all` is `-exif:all#`, and `_exiftool_source`'s MIE container has
  `-exif:all#` after its `-all:all`; it reads the source's ExifIFD names
  first and leaves them out of its final IFD copy (`--IFD<n>:<name>`, A-034:
  Camera Raw's IFD0 OwnerName replaced the camera's ExifIFD one; an
  exclusion also drops the plain group copies after it, so a multi-page
  container is `-xmp:all` + the groups, never `-all:all --EXIF:all`). A printed value converted back is lossy
  (MaxApertureValue f/2.83 → f/2.8, FocalLength 6.62 → 6.6 mm); the value is
  exact to ExifTool's rational precision (an APEX rational is rewritten from
  its number: ApertureValue 8.99999999 can come back 9.00000007). A TIFF never
  gives `-b -Exif` a block (0 bytes, every TIFF measured), so the copy is the
  master's EXIF. A new EXIF copy uses `#` too.
- **One decode per page for the Explorer thumbnail and the page check
  (v2.31.0):** while `_VERIFY_EACH_PAGE` (photo-backup's
  `--verify-roundtrip`), `convert_one` sets the encoder's thread-local
  `_KEPT_DECODE.wanted`; `_make_explorer_thumbnail` then keeps its PAM with
  `_codestream_digest` (sha256 of the codestream payloads), and
  `_decode_jxl_for_verify` takes it (`_take_kept_decode`,
  once) only when the file it checks has the same digest — pixels and profiles
  come from the codestream only. Normal runs keep nothing. (Since rc6 the
  thumbnail's djxl always writes `--orig_icc_out`: a decode in the file's own
  space takes the profile the master carries in XMP when it fits the pixels,
  `_carried_profile_of` — a lossy "skip" master's thumbnail was in sRGB's
  colours, #722.) Anything else decodes as before. Since rc5 the thumbnail comes from
  the page in memory (V2), so the check decodes once on its own; the kept
  decode serves only when that route fails and the file is decoded for the
  thumbnail.
- **Worker memory cap**: the encoder caps `--workers`
  (`_memory_capped_workers`, parity-pinned with the recompressor's unused
  copy). The recompressor caps the full-size cjxl instead
  (`_memory_capped_pipeline` + `_run_cjxl_full`, a semaphore) and spends the
  leftover memory on extra workers that run djxl/magick/exiftool for the next
  files. `WORKER_MEMORY_FRACTION` is 1.0 in both (the encoder's was 0.8
  until v2.19.x; the owner's call, 2026-11-02); `test_constants_agree` still
  does not compare them — they may differ again. A resized
  derivative budgets cjxl by the size it ENCODES (`cjxl_pixels` from
  `_largest_encode_pixels`, #535) and the side steps by the full source.
  **cjxl's threads (V1, rc5):** while a pool runs, each full-size encode gets
  `--num_threads=max(4, 2 × logical cores ÷ encodes at once)`
  (`_cjxl_threads_for`; `_cjxl_threads_while` sets `_CJXL_THREADS` for the
  pool and clears it after, however it ends; one encode at a time: no flag,
  every core) — the encoder's pool, the recompressor's cjxl slots. The files
  are byte for byte the same with any thread count (measured: lossy,
  lossless, `--buffering 0`, 16-bit RGB, 8-bit gray).
- **Leftover temps.** `_ORPHAN_TEMP_RE` (identical in the four) matches the
  run's temps and ExifTool's own temp of one (`<temp>_exiftool_tmp`, #763);
  a serve answer's `outputs` never lists one. Since 2.31.1-dev11 a temp is
  removed only once older than the script's `_STAGING_MIN_AGE_SECONDS` by its
  NEWEST date (`_newest_file_time`: mtime, ctime, birthtime; A-097: the
  decoder removed the recompressor's live temp), **and never one that begins as a JXL while
  its JXL is not there, nor a whole one beside a JXL of the other kind** (with a `jbrd` box or
  without; `_jxl_of_leftover_gone`, T-a: it may be the photo); these are asked
  about once more at the end of the run (`_sweep_leftovers_again`, in `_finish_not_perfect`),
  when the JXL may have been made and its source deleted; `--clean-staging` takes only
  a real uuid4 prefix (A-089), a staging folder or `TEMP_DIR` inside the input
  is refused at the start (`_work_dir_in_input_problem`, A-088), and the box
  rewrites (`_carry_source_boxes`, `reorder_jxl_boxes`) go through a temp and
  `os.replace` (`_write_box_parts`; for a write path that is already a temp,
  a temp of the same length — never 37 characters more, #754's kind). A lone `--delete-skipped` is
  inert in every child's refusals too, as their help says (#756).
- **Re-run defaults differ per script**: the TIFF encoder/decoder default to
  smart sync (source newer than output), the JPEG transcoder skips existing
  outputs. Not a bug — documented in each README.
- **The encoder's smart sync is a date AND a content question (#638).** A
  TIFF newer than its JXL whose sha256 is the master's `jxlphoto-srcsum` (a
  backup restored with a new date) is a SKIP: `_mark_sync_same_bytes` proves
  the pairs once per run, before anything reads `_would_skip`
  (`_prove_same_bytes` for the thumbnail guard, which runs earlier, during
  page analysis). No readable srcsum = the date alone, as before. Never
  "remember" the proof by moving the master's mtime: the recompressor's sync
  compares a master's date with its derivatives' and would re-derive every
  copy. `_would_skip` is encoder-only since then (the recompressor's copy is
  not parity-pinned any more).
- **A JPEG given back over itself is not written** (3.0.0-dev7, transcoder,
  `decode_one_transcode`, status `same`): after the decode and its checks, the JPEG that
  is there and equals it byte for byte stays, with its dates, whatever `--sync`,
  `--overwrite` or the guard say. Written anew it was newer than its JXL, the archive's
  next sync made that JXL again, and the two jobs took turns for ever. Counted as
  `skipped`; a dry run says the same (`_dry_same_jpegs`, which asks djxl, in memory).
  The two lines of `checksums.md5` answer first (`_lines_prove_same`): the JPEG has the
  MD5 of the last line under the JXL's name AND the JXL that of its own `.jxl-md5` line;
  then djxl is not started. One of them missing or other, `--no-verify`, or a run that
  deletes: decoded as ever.
  For a delete it is what this run made: the checksum line (`result[3]`) decides as
  before, and because that JPEG is a person's own it is hashed once more right before.
- **A TIFF that is our own decode of that very JXL, unchanged, is a SKIP too**
  (3.0.0-dev7, `_own_decode`, `_SYNC_OWN_DECODE`, filled at the same place). Decoded
  back beside its JXL it is newer, and a sync at 0.1 made a lossy master from it in
  the place of one without loss. ALL of these, what speaks against one is a No and it is encoded as
  before: the decoder's `jxlphoto-pixsum` is there and still true; it came from THIS master,
  not an earlier one: its `jxlphoto-srcsum` names the bytes the JXLs have now (2.8.1 and
  newer; masters before 2.15 have no History), else its History is the JXL's and the
  decode, no more, and the JXLs of its other pages are of the same split, else the JXLs
  still decode to its pixels (`_is_their_decode`; menu 6 changes the bytes of files
  without a History; `_one_decode`: by the farthest pixel, one step at 8 bits, 64 of
  65535 else, but for a few near black, measured on two djxl versions), and then what
  only the JXL has is no change of the TIFF; **what could not be asked is no No** (a JXL
  that does not decode, an ExifTool without an answer, a locked file): the JXL is kept
  with a warning, for the next step would find all well again and write it over; none of the JXLs is damaged by its
  integrity record; `_metadata_diff` "jxl->tiff" finds nothing changed; and
  **`_common._decode_additions` finds nothing the decoder did not write.** That one asks
  from the TIFF's side: every tag of every page is one the decoder is known to write, or
  it is an addition -- also a tag nobody thought of. What an older decoder wrote in its
  own way with the same value (`_OLD_COPY_MARK`) is excused only where the bytes are named or the pixels proven. (`_metadata_diff` asks from the
  JXL's side and passes over the layout tags, 330, IPTC and Photoshop blocks the JXL has
  none of: the first caption somebody added was not seen.) A tag the decoder learns to
  write needs its line there. jxl-photo's window asks the same function; it knows
  nothing of pixels and of which JXL. A decode that
  holds less than its JXL (`_decode_over_master_why`) goes on being refused and named. `--overwrite` encodes. No
  program is started for a TIFF without the record: a run over new exports costs what
  it did. It proves nothing for a delete: the TIFF is kept; and a look or press of
  `--set-aside` does not ask it (`changed_since`).
- **The small page the decoder makes itself is no photo**, also with `--multipage-mode
  split_all` and `--thumbnail-mode include`: its JPEG preview is not planned
  (`_common._has_decoder_preview`: its own record says one page, and the page has the
  preview's tags and no other), and a small page it rebuilt from its record leaves the
  plan of a TIFF that is an unchanged decode (`_SYNC_NO_PHOTO`).
- **The IPTC block of a TIFF (#640, v2.27.0).** A JXL has no IPTC box, so the
  encoder (a) copies the IPTC fields the XMP lacks into the XMP
  (`IPTC_TO_XMP_FILL`, `_fill_xmp_from_iptc`: a call of its own because
  `-wm cg` is global to a call; only when page 0 has tag 33723 — never an
  extra exiftool spawn for a TIFF without IPTC; nothing into the EXIF; the
  table and the command, `_iptc_fill_args`, live in the common module since
  2.31.1-dev10, and the transcoder's lossy JPEG → JXL runs them too, A-035:
  `_iptc_fill_into_xmp`, only for a JPEG whose APP13 holds an IPTC record,
  found in Python; a `%` name goes through `_IPTC_CARRIER_JPEG`, a 1x1 JPEG
  carrying only those segments, never the MIE dump; since 2.31.1-dev22 it
  also carries the JPEG's IIM record as the 33723 token below,
  `_iptc_token_lines`) and
  (b) carries the block as `jxlphoto-tifftag:33723:7:<hex>` (LONG accepted,
  written back as UNDEFINED; WHOLE whatever its size since 2.31.1-dev9, the
  owner's decision #21 / A-030 — never a #620 veto, and a program's own
  oversized tag — Affinity Photo's document — never costs the IPTC block;
  an IIM living only in a Photoshop block too large to carry rides as the
  33723 token; `_iptc_left_out_note` logs only a block of a non-byte type).
  Since 2.31.1-dev9 the other private tags of a numeric type ride too
  (decision #22: `jxlphoto-tifftag:<code>:<type>:<hex>:<II|MM>`, the TIFF's
  byte order; never a pointer, `_PRIVATE_TAG_POINTERS`/types 13-18, an INFO
  line; the decoder's `_parse_tifftag` reads the values, a LONG8 is left out
  of its classic TIFF). The decoder writes it back;
  recompressed JXL copies carry the `jxlphoto-tifftag` tokens (they can
  still be decoded to a TIFF); a JPEG/PNG never does (#646: `_copy_metadata`
  on a JXL source, `_derivative_metadata_args`). The Photoshop image
  resources (tag 34377, #643) are carried at 4 KB or less, left out
  when larger (`_photoshop_left_out_note`: one WARNING line at the end of the
  run since 2.31.1-dev9, saying the IPTC travels apart; a warning of its own
  for saved paths) — and since 2.31.1-dev17 (round 116, D-9) such a TIFF, and
  one with DNG private data (50740), is in `_unarchived_content_sources`: a
  per-file `Not carried` line, and a delete keeps it —
  and an IPTC block that lives only inside them is found by `_iptc_stream`
  (both routes of the fill). `_exiftool_source`'s MIE dump keeps EXIF and XMP text but turns
  non-Latin IPTC text into `?` (measured 2026-11-11): never copy IPTC from
  its result — a `%` path goes through `_iptc_only_source`. The two routes
  differ, so a test of the IPTC copy runs in a `%` folder AND in one without.
- Shared helpers have ONE copy, in `jxl_photo_common.py` (see "The common
  module" for what stays per script on purpose). `_verify_file_integrity`
  exists ONLY in the transcoder — a JXL/JPEG/PNG/TIFF superset, not a
  shared copy of `_verify_jxl_integrity`.
- The recompressor's recursive finders skip its OWN output folder names
  (`recompressed_jxl`, `JXL_recompressed`, `16B_JXL_small`, `JXL_small`) — plus
  the configured `EXPORT_JXL_FOLDER` (a custom `--export-jxl-folder` must not
  be re-processed as a source on the next run) — but
  only BELOW the input root: pointing a run AT such a folder to compress it
  again is legitimate. A custom (non-shipped) name that hides files is said at
  WARNING, naming the setting (`_custom_output_folder`; the encoder's
  `_custom_decoder_folder` for the decoder's names, #758) — only for files
  with no source beside the folder or in a sibling one (`_has_source_near`:
  a folder of the tool's own outputs must not warn); the skip stays.
- **The wrapper asks the children which files a run takes AND where each
  output goes (refactor C1, v2.30.0), with the run's own command line
  (v2.30.1).** Its file count (`_count_origin_files`) asks each child's
  `_planned_sources(args, read_markers=False)` and its collision walk
  (`_manifest_output_collisions`, folder AND file rows) asks
  `_planned_pairs(args, read_markers=False)` — (source, output) per file —
  where `args` is the child's own parse (`_child_plan_args`) of the argv
  `build_child_cmd(..., quiet=True)` builds for that run (the direct run's
  workflow, each manifest row's `_row_effective_options`): every flag the run
  gets reaches the plan, the resize, `--output-name` and the expert flags
  included (#663, #664 — the plan used to pick its own few flags and missed
  those). `quiet` only silences the notes some rules print; the argv is the
  run's. The walk runs inside `_with_child_marker` with the marker, subfolder,
  folder and exclusion of that same parse (`_child_plan_globals`), restored
  afterwards. Every `main()`/`cmd_*` resolves through the same
  `_planned_output` (encoder `_plan_one`, decoder per page group, the
  recompressor's rename via `_renamed_output` after its refusals, the
  transcoder's three commands), so the wrapper cannot disagree with a run.
  A new rule about which files or where goes INTO the child's function,
  never into the wrapper; a new flag that moves outputs needs nothing more
  than its registry entry. What stays in the wrapper is its own question:
  two rows on one output, one row's output that is another's Source
  (`cross_sink`), the derivatives re-checked only where files collide, the
  split-TIFF page probe, the count's "files of the origin format". The
  decoder names a TIFF after its page group (markers); the scan asks about
  each JXL, an approximation. The transcoder routes once per run
  (`_planned_groups`) and places each file once (`_output_on_route`); an
  auto run's JXL is placed by its jbrd box, read only when the two routes
  would name the output differently, and never for a derivative, which
  re-encodes every JXL (`_auto_jxl_output`, `_derivative_requested` reads the
  flags, not the globals main() fills). Its count places files only in
  modes 6/7, the only ones that leave a file out, and its finders resolve
  one real path per FOLDER (`_iter_by_ext`; #665: a resolve() per file was
  three quarters of a 40 000-file count). `tests/test_plan_is_the_run.py`
  pins the plan to the scripts' own dry runs of the same argv (19 rows).
  The manifest's decision to skip the collision walk reads each row's marker
  from that same parse (`_row_plan_markers`, #708: an `--export-marker` in
  the expert flags), and a JXL → JXL row is in place when the recompressor's
  own plan says so (`_recompressor_replaces_file`).
  Nothing here may open exiftool or a whole TIFF (#652): the count and the
  walk read no marker and no box. `python tools/verdicts.py <old rev>
  <new rev|WORKTREE>` compares the wrapper's counts and collisions of two
  versions on hostile trees (each version in its own process,
  `tools/verdicts_worker.py`); v2.30.0's accepted differences against
  v2.30.0_beta1 are #655–#659.
- **Setting originals aside** (3.0.0-dev3 to dev5; plan 261223_G12, common: "Setting
  originals aside"): `--set-aside-look OUT`, `--set-aside LIST`,
  `--set-aside-back FOLDER` (encoder and transcoder; the first also beside
  `--run-preset`). **For programs, hidden from `--help`:** the three are one
  dialogue (look, show, press, put back) whose safety lies in showing the list
  between two of them; typed by hand, or kept in a preset, a flag or a
  scheduled task, that is gone. The wizard refuses every word that begins with
  `--set-aside` in expert flags (`_expert_flags_problem`). The rules a change
  must keep:
  - **These three delete nothing.** The gates let a source go through one door,
    `_let_source_go`; what it does was chosen at the start of the run
    (`_LET_GO["how"]`: "delete", "aside", "erase"; nothing chosen raises). Never an
    `unlink` in a gate again (a test reads the sources).
  - **The gate decides, at the press, with what it has** (`_aside_prove`: the
    delete gate over the listed photos as skipped sources). The look only says
    what may be asked for (`_aside_judge`), and names EVERY source it found.
    A list is only a file: size, date, JXLs, place and plan are asked again.
  - **Order** (`_aside_move`, `_aside_rename`): JXLs held and hashed again,
    source held, hashed, the bytes those the JXL was made from; the journal's
    "going" line, flushed; the rename through that handle
    (`_HeldFile.rename_to`: never over a file, never to another volume); "done".
    No line, no move. A "going" without its end: look at the disk.
  - **The journal is a help, the folder is the truth** (3.0.0-dev4,
    `_aside_back`): the way back lists what LIES in the dated folder
    (`_aside_lying`) and asks the journal only where each file was
    (`_aside_ledger`: any "going" or "done" of that path, whatever stands
    behind it). A file no line speaks of, a link, a folder that can't be opened:
    each NAMED with its place, exit 1; "0 stayed" is counted in the folder, at
    the end. No journal, or none that says where it was made: every file named,
    exit 1; moved or of another disk: named, exit 2. What the journal says left
    and is nowhere: "NOT FOUND", exit 1. A journal that can't be written keeps
    no photo back. A press writes "already" (never "kept") for a photo that lies
    in its folder from an earlier press, and counts it apart (`already` in "end",
    no reason for exit 1). An original whose size and date are
    those of its line is not read again; else its SHA-256 decides whether it is
    said to be CHANGED (it comes back all the same, exit 1).
  - **A lossy JXL without `jxlphoto-codesum` proves no distance** (`no_record`):
    a plain `cjxl old.jxl new.jxl -d 5` keeps "d=0.05" in its History. Its
    original stays. A master without loss is proven by its pixels.
    `--delete-skipped` still takes the History's word (documented).
  - **No advice of a delete gate in the words of a photo that stayed**
    (`_aside_finding`): they reach the window, which has no such options.
  - **`--set-aside` and `--set-aside-back` are the word and one path, nothing
    else** (`_aside_command`, before the parser). What the run does stands in the
    list as a command line (`args`), refused like one typed
    (`_ASIDE_REFUSED`; `_ASIDE_IDLE`: words of a preset that mean nothing here).
  - **A saved job's look is judged as if its overwrite guard were on**
    (3.0.0-dev7, `_aside_job_command`): `--no-overwrite-guard`, `--strip`,
    `--clean-staging`, `--auto-repair-jbrd` and `--provenance adopt` are left out of the
    look of `--run-preset` (`_ASIDE_LEFT_OUT`), option or expert flag, said in one line;
    the press gets the look's own command line. Only a word without which the look is
    STRICTER may stand there. The backends refuse them typed by hand; a script's own
    `OVERWRITE_GUARD = False` or `"adopt"` counts for nothing (`_aside_settings`). Any
    other refused word (`--overwrite`, `--force-convert`, a size, a colour) refuses the
    folder in the answer, `why` `option`, with the word in `words`; a job that deletes
    gets no look at all (exit 2).
  - **The pixel check goes by the distance the JXL records**
    (`_RECORDED_DISTANCES`, `_gate_check_args`); in a run that deletes, a
    skipped master that says lossless must be pixel-identical too.
  - **The place:** `_aside_base` (the volume's top, or the user's folder), one
    folder a press, one press a volume at a time (`_aside_locked`). Refused: a
    cloud folder, a place inside a folder of the run (a library that IS the top
    of its drive has none), another volume.
  - **`--new-export replace`** (transcoder, JPEG -> JXL without loss; the setting
    `NEW_EXPORT`, a safety setting, `extra.new_export` in a preset) uses the same
    journal and held rename for the OLD JXL, in a folder of its own,
    `<date> older JXLs, keep`. **Never mixed with originals** (`_aside_only`), and
    told apart by `holds` in EVERY "start" line of the journal
    (`ASIDE_ORIGINALS`, `ASIDE_OLDER`), never by the folder's name: such a JXL is
    the only file that gives the older JPEG back, so a delete for good must
    refuse any folder whose start lines do not all say "originals". `_new_export_refusal`
    decides at the planning (equal capture times, the same size in pixels or a
    quarter turn of it, `_other_scene_why`, the archive gives its JPEG back; any
    doubt = refused as before). Never say "surely the same photo": without a
    fraction of a second two frames of a burst pass. Order: `checksums.md5` can
    be changed (`_checksums_changeable`: asked before anything moves, under
    `_md5_db_lock`, for the look holds the file), the new JXL
    proven (`_jxl_reconstructs_to`), "going", the rename, the old checksum lines
    with it (`_edit_checksum_lines`), the new one in place (never over a file),
    "replaced". The place is asked right before the swap
    (`_set_old_archive_aside`, also as `_promote_from_staging`'s last question);
    a step that fails, whatever it raises, puts the old one back, or the words
    say where it lies. `_edit_checksum_lines` and `_checksum_lines_of` raise when
    they can't (tried for `_CHECKSUMS_PATIENCE_S`; "could not read" is never "no
    line"). A JXL that lies in a folder of older ones without "replaced", and an
    empty place: a killed run. EVERY run that would fill the place says it, with
    the option or without (`_say_unfinished_new_exports`), and takes the old line
    along right before its own JXL lands (`_take_waiting_lines`).
  - **The same gap, and the JPEG went too** (3.0.0-beta2, `_mend_cut_exports`, common
    `_aside_mend_cut`): the older JXL is the only file of that photo. Every run of the
    transcoder that reads a folder asks the journals before it looks for photos, by folder
    and not by photo (all the JPEGs of an event can be gone), and puts it back itself. What it
    keeps to: only a line with `ASIDE_NEW_EXPORT` as its reason, `going`, and no `replaced`
    ANYWHERE (`renamed` writes that one first); a JPEG is there when it has any ending of a
    JPEG, or when a photo of the run's own plan goes to that place; "gone" needs a folder above it
    that answers, on the same disk (`_aside_jpeg_state`); the folder of the JXL must be there,
    for else the owner deleted the event; everything is asked again under the lock. A doubt has a
    code (`ASIDE_CUT_WHY`), is named, moves nothing, exit 1. A new JXL that stands there without
    its `replaced` line gets it (`_aside_note_replaced`), or a photo that the owner deletes later
    would come back. Looks and dry runs only say it. **Right before the swap stands `landing`** in
    the journal, and `replaced` is the first thing after it, never under the lock of the run: a
    `landing` without its end is a doubt. `not_landed` takes it back.
  - **Once a run:** a folder list says to each row what another row names (`_cut_elsewhere`,
    `_aside_cut_split`, by the environment): the row that reads the JPEG's folder, else the
    JXL's, else the first that fills it. What another run holds ("busy") is asked again at the end
    (`_aside_mend_again`), and named only then.
  - **The JPEG is known by its bytes** (`new_md5` in the `going` line), else by time, size and scene
    against the older JXL (`_other_export_why`: rated since, or a journal of beta 1): in a folder with
    another name it is there, and no older JXL is named or put back for it. Where that cannot be told
    and the JXL's folder is gone, it is named in full and exit 1 once (`named`), then in one line.
    A JXL that a run put back has a `mended` line (the owner's own way back has none): when that very
    JPEG comes up again, a run without the option finishes what was begun (`_went_back`), as it did
    when the place was empty. `mended_done` stands before the JXL leaves again: from then on
    the owner's way back has the last word, also when the later folder is deleted.
  - **Ten or more, and over half of a step, are never replaced** (`_too_many_at_once`, every run
    with the option): a program that writes into the JPEGs did it every night. The step is one run of
    the script; for a folder list the wizard says what the other rows have (`_count_new_exports`,
    `--new-export-step N:OF`, by dates, and by a dry run where the dates alone would say no).
    `--new-export-yes N` is a person's answer to one run: refused in a preset and in expert flags.
    Nothing remembers a stop: with more photos in the step they can be replaced later (documented).
  - Why a JPEG is not taken as the photo exported again is a code in `[ ]` (`NEW_EXPORT_WHY`);
    the window has a sentence for each (`gui/routine.py`: `AGAIN`, `why.again_*`, `why.cut_*`).
  - The answers are codes (`ASIDE_WHY`) for the program and words for the log;
    a new reason is a new code there. Exit codes: 0 all went, 1 some stayed, 2
    refused or stopped by an error, 130 Ctrl+C.
- **Deleting for good what was set aside** (3.0.0-dev5, common: "deleting for good"):
  `--set-aside-delete FOLDER --set-aside-look OUT`, then `--set-aside-delete FOLDER
  --only LIST --photos N` (encoder: TIFFs, transcoder: JPEGs; hidden like its
  brothers, no other shape is taken, `_aside_delete_words`). The only place where the
  toolkit deletes originals a person set aside. The rules a change must keep:
  - **A person's word:** one dated folder by its name, the look's list, and N, the
    number that person typed; N other than the photos on the list with an empty
    `why` = exit 2. Never by age, never from a job, a preset or a menu.
  - **Proven anew, never by the journal** (`_aside_erase_judge`): the script's own
    `main()` plans and judges the photos (`_ASIDE["erase"]`), then its own delete
    gate proves each one against the JXL that stands there NOW, pixels or rebuilt
    bytes. The journal only says which JXLs to ask (`outputs`), where the photo was
    converted (`_ASIDE["homes"]`, read by `_provenance_ok`) and its SHA-256, which
    the held bytes must have as well.
  - **Order** (`_aside_erase`, in `_aside_step`, shared with the press): JXLs held and
    hashed again, photo held and hashed; "deleting", flushed; the delete through that
    handle; the handle closed (the name goes) while the JXLs are still held;
    "deleted". No line, no delete.
  - **Deleted is only what has its "deleted" line** (`_aside_erased`). A "deleting"
    without its end is asked of the disk, by size and SHA-256: in the folder, at its
    old place, in another dated folder = there. Found nowhere = `untold`, a number of
    its own in the look and the press, named by the way back too (exit 1); never
    "deleted before".
  - **A whole folder is refused** (`_aside_erasable`) unless EVERY "start" line says
    `"originals"`, of a format and version this one knows, one place, one `folder`
    name, no second journal, no line it cannot place, no NUL, and NO `.jxl` in it at
    any depth (`merged`: older JXLs may have been put together with it). A line cut
    short passes only when it shows that it was no start line. "Cannot tell" is a no.
  - **A JXL that was rated or titled since proves its TIFF no more**: the metadata
    check stays as strict as in every delete (the coordinator's decision,
    2026-12-24). `data_differs` says so, in the look already, for a JXL that is
    another file than on the day of the press (`_aside_jxl_touched`; a JPEG's is
    rebuilt there, `_aside_erase_others`). **It never says WHY they differ or that
    it is harmless**: an earlier wording ("given a rating") was untrue of damaged
    pictures, lost EXIF and files that could not be read, and the guide let a
    person delete on it. Only a picture its record does not vouch for is
    `jxl_damaged` (`_aside_differs`).
  - **What stays:** a file the journal does not name, another kind, `no_record`, a JXL
    that lies in a set-aside folder itself, a write-protected photo, a second name.
    Of the empty folders only those go that held what was deleted
    (`_aside_empty_folders`); the journal stays as the receipt.
  - **Never the Recycle Bin** (on a share and with long paths Windows deletes for good
    and answers "done"); the look says so, `recycle_bin: false` in its answer.
- **Originals set aside are no sources** (common: "Originals set aside"): a
  folder `jxl-photo set aside`, or the dated one right below it, that holds
  `jxlphoto_set_aside.jsonl` is passed over by every search, with one line
  (`_AsideSieve`: `_iter_tiffs`, `_iter_jxls`, `_iter_by_ext`, the repair walk,
  the wizard's `_walk_photos`); asked once per folder. **A new walk over photos
  must ask it too.** A file named by hand is no search: it is taken, but never by
  a run that deletes its sources or replaces them in place
  (`_aside_input_problem`, exit 2 in all four scripts), and no run writes into the
  folder: the output folder is asked there, every planned output by
  `_refuse_into_aside` (a look or a press asks it first, `_aside_duplicates`, and
  answers `in_aside_folder`). `--set-aside-back` and `--set-aside-delete`
  are the only ways out of it. The name and the journal's
  name never change: a later version writes them, beta 1 only knows them.
- **What tiff-workflow keeps or left unfinished is no photo** (common:
  `TIFF_WORKFLOW_KEEPS`, `_of_tiff_workflow`; the window: `paths.of_tiff_workflow`, the
  same names, a test compares them): a TIFF below a folder `OLD_TIFFs`, `OLD_TIFF` or
  `OLD_PADDED`, or named like that program's unfinished files, unless that folder or
  file itself was given. Asked by `_iter_tiffs`, by the searches for JXLs to make
  COPIES of (`copies=True`), by the wizard's `FolderAnalyzer._photos` and the window's
  `Collection._walk`. **What gives files back** (the decoder, `--decode
  --force-transcode`) **never asks**: it must leave nothing out.
- **`--rows FILE` beside `--run-preset`** (3.0.0-dev1, `_rows_to_run`): some rows
  of a preset's folder list, in a chosen order. It is for jxl-photo's window and
  hidden from `--help` and from the docs on purpose: whoever writes the file must
  have shown a person every row that stays off, and a person has the CSV itself.
  Never replace it by a shorter copy of the CSV: with two rows on one output the
  whole list is refused, but one row at a time (and the overwrite guard off) wrote
  the second photo over the first one's master. **So every row is read and
  checked, exactly as without it, and only the loop of
  `_execute_manifest_workflow` takes the chosen ones** (`_row_no`, `_rows_off`): a
  new check of a list goes above that point and reads `resolved_entries` whole.
  The file: `{"schema": 1, "preset": NAME, "list": [[source, destination, mode or
  null, {options}], ...], "run": [3, 1]}`, exactly these keys. `list` is what
  `_load_manifest_entries` gives (its rows, and `row_options`), ALL rows, a mode it
  returns as None as null; `run` counts from **1**, comment and empty lines not
  counted. Another preset's file, a list that differs in anything, an empty `run`,
  a number twice or out of range: exit 2, nothing started. The number of the whole
  list stands everywhere: `[1/2] row 3 | ...` at each start, the table's `#`, the
  log's `ENTRIES`, failures and `ROWS SWITCHED OFF, NOT RUN` (`  [2] off | mode 7 |
  path`). Without `--rows` nothing of this is printed.
- **The records of a renamed folder, from the window** (3.0.0-beta2): the encoder's
  `--restamp-moved` takes `--answer OUT` (.jsonl; what became of each master, a line
  as soon as it is known; the table stands above `RESTAMP_KIND`) and `--only LIST`
  (a JSON list of whole paths: these TIFFs and no others). Hidden from `--help` and
  the docs: they are for a program. The wizard passes both on, with
  `--restamp-moved OUT` (.jsonl) and `--only LIST` beside `--run-preset`: each folder is planned with
  the job's own words (`_restamp_command`, by `_aside_job_command`, so a job that
  deletes or overwrites is refused) and nothing is converted; its encoder writes
  `OUT.<number of the row>.jsonl`. A folder without that file, or whose file has no
  `over` line, did not come to its end: never "nothing to do". A Ctrl+C (the
  window's Stop) waits for the master in hand AND its line. What decides stays the
  one thing it was: the JXL names these very bytes (`srcsum`); a photo whose bytes
  differ never gets a record. Before the swap the copy must still carry that srcsum and
  one src alone (another JXL can have taken the name since the batch read), and
  `_changed_since` is asked after the flush. A TIFF or JXL that waits in the cloud
  (`_waits_in_cloud`) is never opened.
  **Two ties go with the old name, and both are kept otherwise:** the journals of
  "Free up space" know a photo by the PLACE it left, so `_aside_left` asks them by the
  bytes too ("bytes": `_aside_places`' `by_sum`, also from the journals above the
  outputs and from every place a copy of a journal names; asked with the overwrite
  guard off as `only` is, for there a rename alone was enough). And what was made from
  the master names it by the bytes of the whole file: `jxlphoto-was:<SHA-256>`
  (`WAS_PREFIX`), one more each time, read by `_ids_then_and_now`; every list of tokens
  that are dropped from a copy, an export or a decode has it, as it has `jxlphoto-only`.
- **Finished JXLs put in order, for a program** (3.0.0-beta2, T-a): the transcoder's
  `--repair-jbrd` (packed JPEGs) and the recompressor's `--refresh-explorer-thumbnails`
  (all others) take `--only LIST` with `--answer OUT`, and in a dry run `--answer OUT`,
  with `--quick` for the boxes alone. Hidden from `--help`, but for the transcoder's
  `--answer`. **The shape of the list, of the answer and every code stand above
  `ORDER_LIST_KIND` (common)**; `_order_list`, `_every_jxl`, `_order_quick`, `_order_run` and
  each script's `_order_one`. What holds: the list says per file which mends are allowed
  (`jpeg`, `camera`, `picture`) and nothing else is done; a file whose size or date is not
  the list's is passed over, also between its two mends (`expect`); our old marks go
  out only with `jpeg` (with `camera` alone a packed file whose JPEG comes back gets its EXIF
  moved and keeps its marks, one whose JPEG does not is left: `marks`); a list
  that cannot be read whole does nothing. The looks for a program walk by `_every_jxl`, so that
  both scripts name the same files; without `--answer` each keeps its own walk. A run killed
  between a swap and its line leaves a file without a line: look again. Never send the dates
  through JavaScript (nanoseconds).
- **No answer is no "no"** (T-a): whoever acts on "the JPEG does not come back" asks
  `_ask_twice` (transcoder), which raises `_NotKnown` for no memory, a tool that did not end and
  two different answers. `_jxl_reconstruct_md5` (None for all of these) is for gates that keep.
  What cannot be tried is no "no" either: a copy ExifTool could not write is `tool` or `full`,
  never `broken` (`_copy_without_marks`). A sum goes into `checksums.md5` only after two answers
  agree (`_until_two_agree`).
- **After the old marks went out the JPEG can be another than the one its line named** (the XMP by
  another version of ExifTool). The line then names what comes back; the sum of before stands
  behind it under `<name>.jxl.jpeg-before-md5` (`JPEG_BEFORE_SUFFIX`; zeros: nobody knows), in the
  same append, and holds until a newer line stands under the plain name (`_jpeg_named`). The look
  calls such a file `back`/`mended`, never `same`. Lines filed for a swap that did not come are
  taken out again (`_take_back`).
- **Marks in a packed JPEG are ours only when the jbrd box asks for an XMP of another length**
  (`_own_marks_in_boxes`): a JPEG we exported has some of its own.
- **A preset of ONE folder run unattended ends as a list of one row does**
  (3.0.0-dev1, `_one_folder_totals`): the same block and the same combined log,
  which jxl-photo's window reads (`Manifest complete: `, the table with its `#
  mode folder` head, `TOTAL files`, `Combined log:` and the path on the next line,
  `ENTRIES`): change none of these words without the window. Its child gets
  `--summary-json` for it. A menu run shows its own screen, as before.
- **`jxl_photo.py preset --json`** (3.0.0-dev2, `_preset_main`): jxl-photo's window
  makes and forgets a preset, and moves the work folder, without the menu. Hidden
  from the help and the docs on purpose: it is no way for a person to write a
  preset (the menu shows what a preset will do before it saves it; this shows
  nothing), and its form may change with the window. One JSON object on one line
  of stdin (none for `folders`), one ASCII line on stdout, in the shape in which
  `setup --json` ends: `{"done": true, "changed": ...}`, or `"done": false` with
  `error` and `why` (a word for the program). Exit 0 done, 2 refused and nothing
  changed, 1 failed. Without `--do`: `{"do": ["save", "forget", "folders"]}`, by
  which the window knows what this version can do; it never asks a question.
  - `--do save`: `schema` (1), `task` (`archive_tiff`, `archive_jpeg`,
    `derive_jxl`), `name`, `source`, `output`, `lists` (the folder its CSV goes to);
    if wanted `filled` (true: the files in `output` are the caller's own, made from
    this source; else one file there refuses it), `workers`, `effort`, `distance`
    (not for JPEGs), `check` (masters; true is all it can be, and they are always
    checked), `size` (long side) and `sharpen` (copies, which are sRGB). Answer:
    `name` ("Travel 2" when "Travel" is taken), `sum`, `list`, `file`.
  - `--do forget --was SUM` with `{"schema": 1, "name": NAME}`: only a preset whose
    sum is still the one `save` gave. The CSV stays, its path is in the answer.
  - `--do folders --value FOLDER`: `FOLDER\staging` and `FOLDER\temp` into the
    settings file (four scripts) and into every preset with a staging folder of
    its own; not into the last job nor the task memory. Dated copies first
    (`<file>.before-<time>`, they stay); both files are read again, and if a folder
    is not in its place each file this command wrote goes back.
  - **No word for deleting, moving, overwriting, an option of the scripts or a
    check turned off** (`_PRESET_WORDS`), and an unknown word is refused, never
    passed over: so no slip of the window can ask for one. Never add one.
  - The writer is the menu's (`ConfigManager`), and so are the refusals:
    `_preset_run_problem` lets the wizard run the preset up to its first child,
    which is noted, not started. A new gate counts here by itself.
  - `_presets_file` is asked first, and the `ConfigManager` here is `_KeptConfig`:
    the menu's sets a file it cannot read aside. A field `ToolConfig` does not know means "newer" (the
    writer would drop it): **a field taken out of `ToolConfig` goes into
    `_OLD_CONFIG_FIELDS`.**
  - `folders` writes two files. What another program saves in between stays: only a
    file that still holds what this command wrote is put back (`_put_back`), and the
    answer says when one was left. Every look at a folder of the request has the time
    limit, `realpath` too (`_key_in_time`).
- **`jxl_photo.py renamed --json`** (3.0.0-beta2, `_renamed_main`, `_Renamed`): an event got
  another name, and its JXLs, made with `--keep-folders`, lie under the old one. Hidden from
  the help and the docs: `look` and `give` are one dialogue, and what lies between them is a
  person's yes. One JSON object on stdin, on stdout perhaps `{"at": "compare", "n", "of"}`, then
  one line; exit 0 done, 2 refused and nothing changed, 1 failed or `half`. Without `--do`:
  what it can do, and its reasons (`RENAMED_WHY`).
  - In: `schema` (1), `steps` (`id`, `kind`: `masters`, `packed`, `copies`; `source`, `output`,
    `on`: false for one that is switched off), `others` (`source`, `output` of every other line
    that works on these disks; `[]` is an answer, a missing word is not); `give` also `old` and
    `new`, the two folders of photos. A copy's source is the output of another step.
  - **Names prove nothing.** A JXL is a photo's by its bytes: `srcsum`; the line in
    `checksums.md5`, else the JPEG it gives back. A look compares up to three photos, a press all
    of them. A copy says nothing of its photo: it follows its master. What cannot be read is a doubt
    (`_RenameStop`), and a doubt is no offer.
  - **An only copy is no older one** (`other_photo`). Other bytes under the name are a photo that
    was saved again only where nothing says another one: not another capture time; not a journal
    of "Free up space" (`_aside_left`, by the old place and by the bytes, also deleted since) nor
    `jxlphoto-only`; and, where no camera wrote one time into both, only where the pictures show
    one scene (`_same_scene`: deleted by hand there is no trace). In doubt no offer.
  - **A JXL whose photo is gone** (`_alone`) goes along when its record names its name in the old
    folder of photos, or in the new one (the event has its first name back), or when it can have
    no record (a packed JPEG, a copy: `lone_silent` in the answer), **and** in the same folder of
    JXLs more photos are proven by their bytes than are missing (`_proven`, else `too_few`): one
    photo copied into another event took a whole archive along. A silent one never where originals of the event
    were freed (`originals_aside`). Else no offer: another source can feed that folder. **The record is a sum of the path, no path**: a second new name
    looks like another source, or like one whose drive is away. Never guess there.
  - **The order:** the JXLs of photos that were saved again leave first, a copy before its master,
    into `<date> older JXLs, keep` (`_AsideForRun`, `_aside_rename`: held, journal first), their
    lines in `checksums.md5` with them; one `os.rename` a step, masters, packed, copies; then what
    was saved meanwhile; then the notes. One rename refused: all go back, then the
    JXLs. With the folder first, or the masters last, a cut leaves states in which a sync refuses
    or writes over. **A JXL never goes back while its folder has the new name**: that would make
    the old one anew, and nobody could finish.
  - **The notes: the copies first** (`_note_copies`), then the masters, by `--restamp-moved --only`.
    The recompressor writes over a copy only where it and its master name one place
    (`_markers_match`), so a copy with the old one was refused at every sync once its photo was
    edited. It is written by the encoder's own `_rewrite_master_relation`, and only where it is
    proven: made from the same bytes as its master (`srcsum`), or naming the same place as that
    one until now (the master was made again, the copy waits), and the master is the photo's by
    its bytes. Else it stays, and is in `not_told`. With the masters first a cut would leave
    copies that no look finds. A small page that only the job keeps (Capture One's, `include` or
    `split_all`) is asked about in a second run: the first plans by the encoder's own settings.
  - Each JXL gets its "replaced" line BEFORE it goes: it waits for nothing, and without the word
    the transcoder takes it for the half of a new export (`_aside_waiting`).
  - **The disk is the only memory.** A second `give` finds which folder has which name; masters
    under the new name whose record still says the old one are the proof that it was cut.
    `unfinished` in the answer: the folders have their name, the notes are not all written; a
    look says so of a folder (`unfinished`), and `give` with `""` as `old` writes them.
  - **A folder below the event counts as renamed only where it is not there under its own name**
    (`_new_below`), and never as the new name of another one that had JXLs of its own: "Selects"
    beside "Day 1" holds the same bytes, and the right JXL of one left for an edit of the other.
  - **A look reads headers first.** More than `_RENAMED_MANY` events at once is a library that was
    moved: `many`, and no photo is read. `others` count for the notes too (`_written_by`): the
    same bytes can lie in a second source whose masters have their right place.
  - **The first state of a photo counts** (`_note`): two steps, or the pages of a scan, read it
    one after the other, and it can be saved in between. After the names every photo is asked for
    size and date, after the notes also those of `other_bytes`, by their bytes. What stays in
    doubt is in `not_told`, with its name.
- **`jxl_photo.py list --json`** (3.0.0-dev7, `_list_main`, `_ListSession`): jxl-photo's
  window reads, checks and saves folder lists. Hidden from the help for the same
  reason as `preset --json`; its exit codes stand in `docs/automation.md`. One process
  while the window is open: a JSON question a line on stdin (8 MB, 20,000 lines of a
  list at most), one answer a line on stdout in ASCII, before it perhaps
  `{"at": "row", "n": 2, "of": 3}`. `{"done": true, ...}`, or `"done": false` with `why`
  (a word) and `error`. A newer question ends a `check` at work (`dropped`), never a
  `save`. `{"schema": 1}` alone says what this version can do.
  - `{"schema": 1, "do": "read", "preset": NAME}`: `name`, `task`, `recipe` (what holds
    for all lines), `differ` (size, colours, sharpening in which they differ or that have
    no word), `kept` (options of the job without a word here), `flags` (its expert
    flags), `locked` (`deletes`, `moves`, `replaces`, `dry_run`: no list is saved from
    it), `also`
    (other presets that run this file), `sum`, `list` (`path`, `sum`, `form`, `said`,
    `changed` and `made`: its times) and `rows` (`n`, `source`, `mode`, `output`,
    `keep_folders`, `subfolder`, `folder`, `exclude`; `found`: no Mode cell, this is what
    the wizard finds; `other`: cells without a word). With `lists` also `ours`. `form`:
    `ok`, `old` (no Mode or Direction), `semicolon`, `tab`, `utf16`, `one_cell` (what
    Excel makes of it), `empty`, `refused` (`said`: the wizard's words).
  - **What is told and what is checked is what the RUN does** (`_run_words`): read from
    the script's own parse of the whole command the wizard builds (`_ListLook`,
    `_ListProbe`), where the job's expert flags stand last and win, and a script's own
    setting holds where the command says nothing. Never the job's fields or a cell. (Only
    when the wizard refuses the job itself, `refused`, the fields must do.) A new word of
    a question needs its reader there; a test asks each one.
  - `check` and `save`: `name`, `task` (`_LIST_TASKS`), `lists` (the folder of the
    window's lists), the recipe's words (`_LIST_RECIPE`), `rows`. **A size, colours or
    a sharpening that are not asked for are not applied**: also copies are sRGB only
    with `"icc": "sRGB"`. A list that exists: `preset` (change it) or `like` (another
    one, the job as it is), and with either `was`, both sums of `read`. An old line is
    `{"n": 3}`, with words for what changes; **every old line is sent once or named in
    `without`**, else `lost`. `check` does not walk over the folders without
    `"walk": true`, and says `"walk": false`: only `save`, or a walk, is the verdict.
    Answer: `name`, `walk`, `writes` (`list`, `preset`), `problems` (`gone`, `circle` and
    `second`, which stop no save), `emptied` (cells a new mode has no use for), `kept_own` (a size,
    colours or sharpening asked for all that lines with their own did not take), `also`,
    `unread` (saved jobs that could not be looked at), and of a save `changed`, `sum`,
    `list` and perhaps `copy`.
  - `why: "list"` has `problems`, each a word and its lines, 200 at most (`more`: how
    many besides): **`rows` are places in the list as it was sent, from 1; `n` their old
    numbers.** `twice`; `inside` (the inner line first); `one_output` (`files`,
    `folder`); `feeds` (the reading line first, `folder`); `output_inside`, `subfolder`,
    `folder_name`, `way`, `drive_root`; `undone` (`word`, `asked`, `runs`: the job's flags
    or a script's setting decide otherwise); `other_list` (`preset`); else `wizard`.
    **The verdict is always the wizard's run up to its first script (`_ListProbe`);
    `_list_problems` only says where it lies**, through the functions the wizard itself
    asks (`_overlapping_rows`, `_export_folder_problem`, `_subfolder_below_marker`).
    Never decide there.
  - Refused whatever the wizard says (`_list_never`, `_other_lists`): `way`, TIFFs back in
    0, 4, 8, or in 2 into the folder of their JXLs or one above or below it, JXL to JXL
    in 0, 8, or 2 into a folder above; `output_inside`, a copy into its own folder or one
    below it; `other_list`, a line whose TIFFs (or lossy JPEGs) land where another saved job
    reads its originals, or whose copies land among another one's masters; a whole drive;
    a job that deletes, moves or overwrites. **A TIFF that comes back is newer than its
    JXL, and the next run of the masters makes a new master from it.** The other side of
    such a pair, the list of the masters, is told `circle` and saved. `second`
    (`preset`), on both sides, and saved: the TIFFs come back into a folder of their
    own where the masters' job reads too (its modes 3, 8, ...), and its next run makes
    a second JXL of each beside the master (`_Reach.comes_below`; never in 6 and 7, where
    the encoder passes over the decoder's folders by their names). `_Reach` says who
    reads and writes where, by the folders alone. No word for an option of the scripts.
    Never add one.
  - A `derive_jxl` list with a `size` has `on_downgrade` and `on_regeneration` at
    `convert` in its job (`_SMALLER_COPY`), so has `preset --json`, as the window's Convert
    asks for a copy with fewer pixels; never without a size or with 0. They come and go with
    a size that is changed in the window's own list, are not named in `kept`, and a person's
    preset never gets them. The job can't tell a photo that is smaller than the size already.
  - **One writer of lists** (`_list_header`, `_row_destination`, `_list_text`): Auto
    Mode's file and this one's are the same bytes for the same lines. A list that is
    changed keeps its other lines, comments, line ends and BOM letter for letter
    (`_list_as_it_was`), and what is to be written is parsed again first (`_same_list`).
    A derivative column that is new in a list gets the job's own value in the old lines:
    an empty cell there means "none".
  - **One save, one file that counts:** only lines, the CSV under its own name; only the
    recipe, the presets file; both, or a new list, a new CSV and then the presets file.
    Never a new CSV for lines alone: its path is in the preset's sum. The walk is made
    before the lock; under it both sums, the settings and the marker are asked again, and
    the list's sum once more while the file is held against writers, until the new one has
    its name (`_replace_held`).
  - Beside each of the window's lists `<list>.csv.before`: the version before, once, the
    sum by which this command knows its own file, and the presets file it was made `for`.
    `_sweep_lists` takes such a list away a day after no preset names it, only when it was
    made for THIS presets file and is unchanged: `lists\own` serves every jxl-photo of the
    user. What it cannot tell stays.
  - The window's own list is one in the folder `lists` that one preset runs
    (`_whose`). **Any other is changed only with `"yes": true`, the person's yes to THIS
    list** (the window asks and remembers it); else `not_ours`, with `also`. Then a
    dated copy first (`_dated_copy`: `<list>.csv.before-<time>`, whole or not there,
    never over another; the answer's `copy`), and **every byte but the changed line's
    stays**: BOM, line ends, quoting, spaces, comments, a last line without an end. A
    column that is missing is added at the end of the header alone: a shorter line has
    an empty cell there, which means what it did before (where it would not, a size
    the job says in a way without a word, `column` refuses it). One the wizard cannot
    read is not changed (`form`). Its recipe is the presets file alone, with a dated copy
    of that; lines and recipe at once are refused (`both`): a new file would leave the
    person's behind, unread. `forget` is for the window's own lists only.
  - The other words of `why`. For a person: `no_preset`, `no_list` (a job of one folder),
    `gone` (the list's file), `letters` (an old code page), `unreadable`, `changed` (since
    `read`; `what`: `list`, `preset`), `held` (another program has it open), `read_only`,
    `full`, `no_answer` (a share; `drives`, `rows`), `not_written` (the presets file),
    `newer` (a presets file of a newer version), `settings`, `settings_delete`, `busy` and
    `again` (another program in the same moment: ask once more), `preset` (a job that
    cannot be read or changed), `empty`; and with `word`: `lists` for that
    folder `missing`, `not_a_folder`, `not_readable`. Slips of the window: `request`, `word`, `value`,
    `missing`, `command`. `failed`: a fault of this program, `error` says which.
- **`--keep-folders`** (3.0.0-dev2) changes only where mode 2 writes (`_kept_root`,
  common, asked by each script's `_planned_output`). Refusals in ONE place
  (`_keep_folders_problem`), asked by the four scripts, by the wizard's gates
  (`_gate_keep_folders`) and by `preset --json`. **The output folder never lies in the
  input**, by its name, its real place or a junction in the input that leads to it,
  and no junction in it leads back into the input (`_link_into`, both ways): two versions that allowed it wrote over somebody's photo. Never
  allow it again; a file that is there already is judged by mode 2's own rules. A guard
  that treats mode 2 as dropping the folder (`_run_collapses_structure`) stays as strict
  with it. A preset of one folder is saved with the flag among its expert flags too
  (`_KEEP_FLAG`): older versions refuse that, and passed over the option. The manifest
  generator never writes the `KeepFolders` column: an older version refuses a list
  that has it.
- **The dry run's `overwritten`** is `_dry_run_replaced` (common) over the outputs
  the real run would WRITE: a new skip or refusal of a worker leaves that list too
  (`tests/test_v300_k1_dry_replaced.py` runs both and compares).
- **The modes 6/7 anchor** is `_marker_anchor_index` (#601, parity-pinned in
  the four backends): the first marker match at or below the INPUT root,
  else the closest one above; a path not under the root keeps the first
  match. Never search the absolute path from its start again
  (`Lightroom_Export` above the library matches `_EXPORT`), and never anchor
  on the output folder: until #660 the decoder and the transcoder passed it
  when an output positional was given (an explicit manifest Destination), and
  their outputs landed in `Lightroom_Export/<folder>/<the library's path>`.
  Both sides are ABSOLUTE (A-060, 2.31.1-dev12): the function compares an
  absolute root, every caller passes the parts of the absolute path
  (`Path(os.path.abspath(p))`), and every `main()` makes the input and output
  absolute right after the parse (`_absolute_io`, common; abspath, never
  `resolve()`) — a relative input from inside `_EXPORT` found no marker.
- **Modes 6/7 go through no link** (3.0.0-beta2; common: "Links in the library"). Three rules that sorted
  the ways to a photo by kind were rejected, each by a combination of links nobody had thought of: never
  judge a photo by its route again. The search enters no link (`_walk_of`), so its list is that of the
  library without its links by construction; `_RunLinks.settle` names each link, looks behind an unanswered
  one by names alone, and takes out the photos whose result would lie behind one; the locks
  (`_source_held`, `_landing_problem`, `_through_link`, `_from_behind_link`) ask the TAG of every folder on the
  way right before the act, never a resolved path (on a share a link to the server's other disk resolves to
  its own path). A new place that deletes, moves or writes a photo in these modes asks them too. The script's
  `_LINKS` holds the links of the run: `_links_begin` at the top of every `_find_sources` sets it, None in
  every other mode, where all of this sleeps: those modes go through links as they always did. The walk asks
  the path object (`listed_below`), so the window's listing answers it (gui/quick.py). Exit 1 while something
  waits (`_links_wait`), last lines in `_links_end`. A folder's name is asked as a path below it reads it
  (`_inner_name`): "Trip " is a folder of its own, and for "2024." Windows opens "2024", which may be a link.
  Convert's copies of TIFFs and JPEGs are made by two scripts: where they go says the one that writes
  (gui/where.py: `results_elsewhere`). `_behind_its_link` (jxl_photo.py) says for two rows of a list what the
  outer one leaves out. `tests/test_modes67_links.py`: its random trees compare
  with the tree without its junctions, and "locks alone" puts the old search back.
- Below the export marker, modes 6/7 of the decoder and the recompressor skip
  the OTHER tools' JXL output folders (#565: `_skip_other_tool_output`, names
  from the siblings' settings via `ast` plus the shipped defaults, per-script
  tables `_OTHER_TOOL_*` — the decoder's names the recompressor's
  `EXPORT_JXL_FOLDER`, `CONVERTED_JXL_FOLDER` and `JXL_FOLDER_NAME`, A-082;
  helpers parity-pinned). Never a folder the encoder
  writes masters into (`_MASTER_FOLDER_SOURCES`: `EXPORT_JXL_FOLDER`,
  `CONVERTED_JXL_FOLDER`, `JXL_FOLDER_NAME` — `converted_jxl` is the
  transcoder's name too, M1 of the 261103 review), never mode 7's requested
  subfolder; the transcoder's decode is not folder-filtered (it is how a JPEG
  archive comes back). The wrapper asks the child (`_planned_sources`), never
  a copy. On top of that, the decoder, the recompressor and the
  transcoder's decode leave out DERIVATIVES by their `jxlphoto-derived`
  marker in mode 6 and in mode 7 without an explicit subfolder (#602:
  decoder's marker read, `_drop_derivative_inputs`,
  `_drop_derivative_pairs`); an unreadable marker keeps the file. The
  wrapper's `_without_derivative_collisions` re-checks colliding files.
- **A pixel decode is a full copy only when `_integer_decode_keep_reason`
  (common) proves it:** no float, no more than 16 bits, the frames kept, and
  (#750) at most one extra channel, Alpha — jxlinfo's `RGB+Alpha+Depth` is
  not one (the toolkit's RGB + IR masters read `RGB+Alpha`). Two readers:
  jxlinfo when it answers (`_reduced_by_integer_decode`) and the codestream
  header read in Python (`_header_image_info`, checked field by field against
  libjxl 0.13.0 and against jxlinfo); either saying "reduced" keeps the JXL,
  neither answering keeps it (`_INTEGER_DECODE_UNKNOWN`; #774/#775, the
  owner's decision #4). Never widen what the header reader accepts without
  the same comparison.
- **A JXL → JPEG or 8-bit PNG never deletes its source (#600, owner's
  decision T-B).** The transcoder refuses `--force-convert --decode` to
  JPEG/8-bit PNG with `--delete-source` (exit 2) and both lossy gates keep
  such a JXL per file (`_lossy_decode_keep_reason`); the wrapper refuses the
  direct run before the HHMM token (`_lossy_decode_never_deletes`) and drops
  the delete from a manifest row. The bit-exact recovery and a 16-bit PNG
  still delete. Do not reintroduce a lossy-decode delete path.
- **A lossy JPEG → JXL holds the FIRST image of the JPEG only (#641).** An
  HDR gain map (Android's Ultra HDR, ISO 21496-1, Apple's: a second image
  after the picture) is not in it, so both lossy delete gates keep such a
  JPEG (`_gain_map_keep_reason`, next to `_lossy_decode_keep_reason`) and the
  encode warns per file. So do a Motion Photo (`MotionPhoto`/`MicroVideo` in
  its XMP) and any data after the picture that no MPF index explains
  (`_jpeg_trailer_keep_reason`, #748; `_jpeg_main_eoi_end` finds where the
  main image ends) — complete JPEG images there are a camera's previews,
  copies like an MPO's (`_tail_is_jpeg_previews`, the owner's call) —, and a
  lossless archive takes at most `_JBRD_TAIL_MAX` (4,260,096) bytes after the
  picture, the format's own limit (#1125: class F on the lossless route, and
  no message advises `--force-transcode` then), and
  `_copy_metadata` drops the GCamera Motion Photo XMP. `_jpeg_gain_map` reads the JPEG's APP1/APP2 segments
  itself (no exiftool run; the whole file only behind an MPF index) and
  raises OSError = "cannot tell" = keep. Whether the source IS a JPEG is
  read from its content, never its name (`_is_jpeg_file`, FF D8; #807: an
  Ultra HDR JPEG named `.png`; also `encode_to_jxl`'s `is_jpeg_input` and the
  reconstruction gate); a source that cannot be read is kept. A camera's MPO
  (previews) is not a gain map; a `jbrd` output holds the whole file and is
  not judged. Any new
  delete path for a pixel re-encode of a JPEG needs the same gate. **What the
  pixel re-encode does not carry (round 116, 2.31.1-dev17, D-3):** ONE table
  each, `_JPEG_SEGMENT_POLICY` (by APPn signature: carried / structure /
  preview / mpf / irb; anything not listed, COM included, is `left_out`),
  `_IRB_POLICY` (8BIM ids: IPTC carried, the digest and thumbnails not
  content; 0x03ED carried only when it is the one left and says the EXIF's
  resolution, `_resolution_info_matches`; an empty COM/APP11 is "empty",
  `_EMPTY_SEGMENT_MARKERS`; the `Ducky` APP12 is "ignored" only as its Quality
  record alone, `_ducky_quality_only` -- the owner's D-3, narrowed by the
  re-check: 0x03ED exactly 16 bytes, unnamed, every unit the EXIF's; empty
  = at most 4 NUL bytes), `_PNG_CHUNK_POLICY` + `_PNG_TEXT_POLICY`; `_jpeg_left_out` /
  `_png_left_out` read them, `_segments_keep_reason` /
  `_png_chunks_keep_reason` keep the source in `_why_keep` (the convert path,
  `--delete-skipped` and auto mode alike; never the jbrd route), and
  `_note_jpeg_left_out` (ONE line per JPEG: gain map, tail and segments
  joined) / `_note_png_chunks_left_out` say it per file with or without a
  delete. `_jpeg_left_out` walks the whole main image to its EOI
  (`_jpeg_walk`: a segment between the scans counts), `_png_left_out` past
  IEND. An MPF index explains the tail only when every entry after the first
  is a Large Thumbnail (0x010001/0x010002) AND each is one
  (`_mpf_previews_problem`: inside the file, a complete JPEG within its
  declared size, smaller than the picture, only padding around it but up to
  `_MPF_FILL_MAX` bytes of a camera's fill before it -- a Panasonic TZ10's 200);
  images appended without one are previews only
  when smaller on both sides and no XMP Container/GDepth/GImage is there
  (`_tail_is_jpeg_previews`); a malformed index is content.
  `tests/test_crossfix_r116_left_out.py` fails on a table entry without a
  case. A lossy JXL that keeps its source's profile as an ICC blob is
  compared after its decode is converted to that profile
  (`_decode_in_source_colours`, imagecodecs' littleCMS with the raw profile
  bytes; any failure = KEEP, M-1). Not
  carried into the JXL: the `jhgm` box exists, cjxl/djxl 0.12 cannot write
  or apply it. The XMP that announces a gain map (`XMP-hdrgm`,
  `XMP-GContainer`) is removed by `_copy_metadata` from every output of the
  convert path (#645); the lossless archive is never edited.
- **Orientation of a JXL made from a JPEG (#623, v2.26.0).** cjxl keeps the
  JPEG's pixels as stored and puts the EXIF Orientation in the CODESTREAM
  (lossless and lossy alike); djxl, and cjxl reading a JXL, turn the pixels
  upright. So every output made from such a JXL resets the copied EXIF
  Orientation to 1 and removes XMP `tiff:Orientation` — and since
  2.31.1-dev10 (A-036) clears the IFD1 thumbnail (stored, lying order) and
  swaps ExifImageWidth/Height for 5-8, in the same `-tagsfromfile` command
  (the decoder drops `_IFD1_CLEAR`: a TIFF's IFD1 is its next page; a JPEG
  turned back to its stored order passes `upright=False`, and when it comes
  from a recompressed copy — upright, its EXIF sizes swapped already — the
  sizes are put back the way of the pixels, `_stored_size_args` — never on
  a resized output, whose own command writes its sizes: the swap is read
  from the copied tags, the master's full size)
  (`_orientation_reset_args`; the value comes from `_jxl_orientation`:
  `jxlinfo` first, else `_header_orientation` reads the codestream header in
  Python (#636) — never call `_codestream_orientation(_jxlinfo_text())`
  alone for it again; in the decoder the XMP line
  must ride on the LAST exiftool call — the XMP block copy comes after the
  EXIF one). The transcoder's JPEG is the exception (`JPEG_ORIENTATION =
  "original"`): `_stored_orientation`, then ImageMagick turns the pixels back
  (`_UNROTATE_MAGICK`, exact permutations, always through `_via_magick`;
  4:4:4 forced when that route was taken only for the turn, since ImageMagick
  drops to 4:2:0 below quality 90) and the tag is written back. A
  recompressor re-encode loses the codestream value, so it writes
  `jxlphoto-orientation:<n>` once (`_orientation_marker_lines`): carried by
  the XMP copy, by the decoder (NOT in `_is_internal_marker`) and by the
  encoder (NOT in `_INTERNAL_RELATION_PREFIXES` — it rides along as a user
  value), dropped from every JPEG/PNG the transcoder writes. Never in a jbrd
  container or a verbatim copy. PNG and TIFF outputs stay upright. A TIFF →
  JXL chain has codestream 1 and keeps the TIFF's own tag. The transcoder
  looks for the token in the plain XMP box first (`_xmp_box_mentions`; a
  `brob` XMP or an odd file = None = ask exiftool), so a JXL without it costs
  no exiftool run. `_jxlinfo_text`
  answers from a small cache keyed by path, size and mtime;
  `_jxlinfo_colour` reads through it.
- **The codec's own metadata in a decoded PNG/JPEG (#630/#631).** djxl writes
  the JXL's EXIF/XMP into a PNG as `Raw profile type` text chunks and into a
  JPEG as APP1 (ImageMagick carries it on): exiftool fails on such a PNG when
  it has EXIF and no XMP, and on either when the EXIF is malformed. Since
  2.31.1-dev22 both are removed ALWAYS before `_copy_metadata`
  (`_drop_djxl_png_profiles`, `_drop_jpeg_codec_metadata`): the EXIF block
  is written as stored, InteropIFD included, so nothing the codec wrote is
  needed (the #631 retry is gone). The tag-by-tag fallback still names
  exiftool's "unsafe" tags (`InteropIndex`/`InteropVersion`, #637; cleared
  again on an `--icc-profile`/`--to-srgb` output, they name the source's
  DCF colour space -- on the block route, `interop_clear` of the editor),
  and `_exiftool_source`'s MIE dump passes `-unsafe` (without it a `%` path
  loses them before any copy). Never `-m` on the toolkit's own
  initiative: a copy that still fails is the file's error (#571). The one way
  to `-m` is the decoder's opt-in `EXIFTOOL_IGNORE_MINOR` /
  `--exiftool-ignore-minor`, for maker notes exiftool cannot parse (they
  block every write to a TIFF): off by default, refused with
  `--delete-source`, not in the overlay; a default run lists such files at
  its end and names the flag (`_note_minor_metadata`).
  `_run_exiftool_argfile` (four identical copies) adds the `-m` when the
  script's globals have the setting on — only the decoder defines it.
  The other direction (#639): until 2.31.1-dev21 a lossy JPEG → JXL whose
  cjxl-copied EXIF was malformed got a second encode without it; since
  dev22 (round 121) the JPEG's block is written as stored, LAST, after
  cjxl's copy is taken out, so such a JPEG (a broken IFD1, maker notes
  ExifTool cannot parse) converts in one encode and keeps its codestream
  orientation. A failure that names the maker notes still gets the
  `--force-transcode` hint (`_with_makernote_hint`).
- **ImageMagick and a standard sRGB profile (#635).** Reading a PNG,
  ImageMagick drops an `iCCP` it recognises as one of the standard sRGB
  profiles (Windows', most cameras' and phones'); writing one, it writes an
  sRGB chunk instead of the profile. So: never ask `magick` for a PNG's
  profile (`_png_iccp` reads the chunk — parity-pinned, transcoder +
  recompressor); always ASSIGN the source profile explicitly
  (`+profile "*" -profile <file>`) before a target one, or the target is
  assigned instead of converted to; and a magick command that writes a PNG
  whose profile matters passes `-define png:preserve-iCCP=true`
  (`_MAGICK_KEEP_ICCP`, the recompressor's `_TEMP_PNG_ARGS`). A test for this
  needs a RECOGNISED profile (`sRGB Color Space Profile.icm`): one built by
  littleCMS/Pillow never triggers it — which is how the whole suite missed it.
- **`jxl_photo.py setup` (the tools on PATH, `# === SETUP` section).** It
  writes PATH values only through `_write_path` (re-read and compare-and-swap
  against what the diagnosis read, a backup in
  `%LOCALAPPDATA%\jxl-photo\path-backups\`, the write, the
  `WM_SETTINGCHANGE` broadcast, a `changes.log` line), never `setx` (it cuts
  at 1024 characters) and never PowerShell; the system PATH only through the
  elevated `--apply-system-path` plan (`_elevated_system_path_edit` →
  `_apply_system_path_plan`, the plan's SHA-256 checked). The suite and
  `tools/ui_tour.py` set `JXLPHOTO_SETUP_PATH_STORE` (a JSON copy of the
  values, `_JsonPathStore`) and a throwaway `LOCALAPPDATA` — conftest pins
  them, `tests/test_setup_tools.py` asserts it: no test touches the
  registry, and neither may a by-hand run (only the read-only `--check`).
  conftest also replaces winreg's writers (`SetValueEx`, `DeleteValue`, ...)
  with a refusal, so a test that drops the variable still writes nothing.
  Each backup names its store (`_store_id`: `registry` or `json:<file>`) and
  `[z]` restores only one of the store in use. A suggested fix (`[f]`) never
  removes a user folder that holds other programs (a losing copy does no
  harm; `[r]` still can, naming them); a folder with `;` or `%NAME%` in its
  path is never written into PATH.
  `_SETUP_TESTED_TOOLS` / `_SETUP_TESTED_PACKAGES` change together with
  jxl-photo-exe's `build.py` (`TOOLS`, `REQUIREMENTS`) and the "Tested with"
  sentence of `docs/install.md` (the same test enforces it). The winner of
  each tool mirrors the scripts: PATH order, and for ExifTool the NAME order
  first (`exiftool`, `exiftool-k`, `exiftool(-k)`); every probe runs with
  stdin NUL. A winner is an `.exe` (`_SETUP_STARTABLE_EXTS`, `_startable`:
  CreateProcess adds `.exe` only — a `.cmd` shim is `NOT_AN_EXE`; the
  suite's fixture widens it for its `.cmd` fakes), and a copy next to the
  running python.exe or in the current folder, which Windows starts before
  the PATH, is a finding without a fix (`_prepath_findings`): only PATH
  entries are ever written.
- **Which programs run (round 131).** `.jxl_photo_programs.json` (beside the
  scripts, else the user folder; `JXLPHOTO_PROGRAMS` = another file, empty =
  none, what the suite and the tools set) holds a list of versions and, under
  `use`, up to four places: `masters` (libjxl for the encoder, 0.11.2 on),
  `libjxl` (the rest, 0.12 on), `exiftool`, `magick`. Read, checked and obeyed
  in ONE place, common's `_use_chosen_programs(folder, __file__)`: each
  script's `main()` right after the temp-folder check, `_serve` before its
  first line, the wizard's `_main`. Once per process and role (encoder,
  wizard, other). It puts the chosen folders at the END of the process's own
  PATH (so that every `shutil.which` finds one; never in front, where another
  tool of that folder would win) and every start of a tool names the file:
  `_start_tool` (`_run_captured`, `_run_to_memory`, `_spawn_exiftool_server`)
  and `_tool_version` pass `_chosen_exe(cmd)`. The PATH alone is not proof:
  Windows looks beside python.exe and in the current folder first, and a
  folder that goes away lets the next copy run without a word. **A new place
  that starts a tool goes through `_start_tool`**
  (`test_every_start_of_a_tool_asks_for_the_chosen_file`). `_CHOSEN` maps all
  three ExifTool names to the one file. A choice that cannot be obeyed is one
  line and exit 2 before any log folder; "cannot tell" is never "nothing
  chosen". Never read the file from the current or a photo folder, never take
  arguments from it. The wizard keeps the masters' cjxl apart
  (`_CHOICE["masters"]`, `_masters_cjxl`), refreshes itself and its loaded
  scripts after a setup (`_refresh_programs`), and tells its children what it
  added (`JXLPHOTO_PROGRAMS_ADDED`), so a choice taken back does not
  live on in them. A test of the current-folder rule must take
  `NoDefaultCurrentDirectoryInExePath` out of the child's environment (some
  shells set it).
  Every file and folder made in a place the person chose goes through
  `_new_file_in` / `_new_folder_in`, never `tempfile.mkstemp` / `mkdtemp`: up
  to Python 3.12 those try again without end, silently, in a Windows folder
  that refuses writes (#1143).
  The setup's half (`# --- The programs jxl-photo runs`): the file is written
  only by `_write_programs_file` (a lock in the temp folder, compared with what
  was read, swapped), nothing there deletes a program's files, and every
  question's default is the careful one. An archive or a link
  (`_take_archive`): known by SHA-256 (`_SETUP_TESTED_TOOLS`,
  `_SETUP_KNOWN_ARCHIVES`), else judged by its LIST alone
  (`_look_into_archive`) and nothing of it unpacked or run before the yes.
  `setup --json` (`JsonLinesUI`) is one more UI over the same functions: a new
  question works there by itself, its qid is the window's contract. In the
  Windows program (`sys.frozen`) `report.own` is what runs when nothing is
  chosen, and neither pip nor the elevated step is ever started.
- **Wrapper options live in `REGISTRY`** (`jxl_photo.py`, `# === OPTION
  REGISTRY ===`). Both the direct run and every manifest entry build the
  child's argv through `build_child_cmd`; never add a flag to a builder by
  hand. To pass a new child flag: one `Opt` (directions, kind, group, level,
  label, help, where its value lives — `legacy_key` or `value(ctx)`), or a
  `_policy_*` rule when it needs more than "emit when set"; the value comes
  from the run or the child (`_workflow_or_child`), never a literal default.
  A flag the wrapper deliberately does not pass goes in `NOT_OFFERED` with the
  reason, a flag of a maintenance screen (menus 5-8) in
  `MAINTENANCE_FLAGS`. `tests/test_wrapper_option_registry.py` fails on an
  undeclared child flag; `tests/test_wrapper_argv_golden.py` pins the argv of
  25 runs (regen only from a known-good commit:
  `JXLPHOTO_REGEN_ARGV_GOLDEN=1`). A flag the wizard does not ask about takes
  `legacy_key="extra.<id>"`: its value lives in the run's `extra_options`
  (saved as `last_extra_options`, so presets keep it), the review's `[a]`
  screen sets it (`_all_options_screen`; essentials and delete rules stay in
  the review rows / the mode step's `[D]`, `danger=True` asks first) and the
  review lists it. Combinations
  go in `requires`/`conflicts` (ids), checked by `_registry_rule_problem` on
  the screen and in `execute_workflow` before any HHMM token — e.g.
  `--restamp-then-sync` conflicts with the deletes and Overwrite. Expert
  flags are parsed with the child's `build_parser()` before the run
  (`_expert_flags_problem`) and a `--mode` there is refused
  (`_flags_set_mode`): every pre-run check judged the wizard's mode. "Do
  the flags delete / set the mode?" is the child's own parse too
  (`_child_flags`): every caller of `_flags_request_delete` /
  `_flags_set_mode` / `_append_expert_flags` passes the direction
  (`tests/test_flags_ask_the_child.py`), and reading the tokens is only the
  fallback when the child cannot be imported — it reads the exact spellings
  (since v2.30.0 every child refuses an abbreviation).
  Never re-implement argparse's rules (abbreviations, spellings) in the
  wrapper again: six bugs came from that copy.
- **The UI layer** (`UI`, `PlainUI`, `RichUI`, `ScriptedUI`) asks by
  question id (`opt.screen`, `opt.<id>`, `restamp.*`, `icccache.confirm`,
  `settings.*`); tests answer by id with `ScriptedUI` (a question with no
  answer left is an error). Since v2.22.1 EVERY question goes through it
  (`job.*`, `review.*`, `mode.*`, `delete.*`, `menu.main`, `presets.*`,
  `session.*`, `manifest.*`, `auto.*`, `thumbs.*`, `jbrd.*`, `gate.hhmm`):
  `tests/test_ui_layer_everywhere.py` fails on an `input()` or a
  `Prompt/Confirm.ask` outside the UI classes. The older questions keep
  their two wordings through `ask_line`/`ask_yes` (one Rich text, one plain
  text, one qid); `markup(rich, plain)` prints per renderer (`rich=None` /
  `plain=_SILENT` = nothing there), and a hand-built Rich table is drawn
  only when `ui.is_rich`.
- **The wizard's back (`<`).** In a New job (menus 1 and 4) the answer `<`
  goes back one step; everywhere else it is refused with one line
  (`_BACK_OFF_NOTE`) and the question is asked again. It is recognised ONCE,
  in the UI layer (`_back_typed`: PlainUI's `_input`, Rich's `_BackPrompt` and
  `_YesNoConfirm`, ScriptedUI's `_answer`; never in `ask_raw`, the HHMM),
  only inside `_back_scope(True)` — and `new_job_flow` is the only place
  that enters it. It raises `_GoBack`, a BaseException: an `except Exception`
  between a question and the driver must not eat it. `new_job_flow` runs the
  pages of `_JOB_PAGES` in order and keeps a deep copy of the job
  (`workflow`, plus `_delete_panel_count`) taken as each page starts: `<` at
  a page's first question restores the copy of the previous page that asked
  something and runs it again; `<` at a later question runs the SAME page
  again from its own copy — so a `<` anywhere in [D], Auto Mode or the
  manifest questions is back at the mode list with nothing of them left
  (never one question back there: its answers depend on each other and two
  of them are confirmations). The review is a hub: `<` at `review.action` is
  the previous page ([b] still goes to the mode step), `<` inside one of its
  questions (a row, [x], [s]) cancels that question and restores the job as
  it was, and the [a] screen keeps the options already changed. While a job
  runs (`execute_workflow`, entered with `_back_scope(False)`) back is off: a
  `<` is never a yes and never skips a confirmation. EOF and Ctrl+C are
  never "back". Going back never remembers what was typed further on.
  **Added without care:** a row or an `Opt` of the review; a question inside
  an existing page function; a maintenance screen (back is off there by
  itself). **What breaks it:** (1) a page that keeps state anywhere but in
  `workflow` — an attribute on `self`, a module global, the config (nothing
  is saved before the review's [s]/[d]/[r], #319f), a file: the copy cannot
  take it back; (2) a value `copy.deepcopy` cannot copy put into `workflow`;
  (3) a question asked around the layer, or a new UI question method that
  does not call `_back_asking`; (4) a bare `except:` or `except
  BaseException` around a question; (5) a step called from `new_job_flow`
  outside `_JOB_PAGES`; (6) a confirmation asked at run time outside
  `execute_workflow`. **A new question:** give it an id; list the id in
  `_JOB_PAGES` (the page that asks it), `_RUN_QUESTIONS` (asked while a job
  runs) or `_BACK_OFF_PREFIXES` (a screen without back); if it is a New job
  question, give it an answer in the scenarios of
  `tests/test_wizard_back.py`, which then tries a `<` at it by itself. **A
  new page:** one entry in `_JOB_PAGES`, one function in `new_job_flow`'s
  table, state in `workflow` only, one scenario. The tests fail on an
  undeclared id, on a page function (or a menu method it calls, as far as
  the calls go) that writes the config or sets an attribute, and when going
  back and forth gives another job than going straight.
- **The review** (`_review_init` + `_review_rows` + `_review_screen`) starts
  every job at the state the old Steps 6/6A left when every question was
  answered with Enter, so `[r]` at once runs exactly the old wizard's run:
  `tests/fixtures/review_default_argv.json` pins it per task (regenerate
  only from a commit that still had the old wizard:
  `JXLPHOTO_REGEN_REVIEW_GOLDEN=1`). A new essential question is a row with
  its own rule (what is not offered with `[D]` or in place says so); an
  option of the old Step 6A is an `Opt` the `[a]` screen can edit.
- **Jobs and presets v2** (`# === JOBS ===`): a preset is `{"schema": 2,
  "job": ...}` PLUS the v1 `last_*` snapshot made from the job, because
  `~/.jxl_tools_config.json` is shared with older copies (the execution
  copy, jxl-photo-exe) whose `--run-preset` reads only `last_*`. Every
  replay goes through `_run_saved_session(_preset_session(p))`;
  `job_from_session_v1`/`session_v1_from_job` are lossless (test with the
  owner's real presets, `tests/fixtures/owner_presets_v1.json`). The last
  job stays in the `last_*` fields. **A NEW job starts from the last run of
  its own task** (`ToolConfig.task_memory`, not a `last_*` name, so no
  snapshot or preset carries it; read through `_task_memory(workflow)`,
  #704/#705); a value equal to the script's setting is kept there as None,
  "the script's own" (`_script_own_fields`, #709). A new read of a `last_*`
  value on a new-job path goes through `_task_memory`. **The last job saved
  is the run:** `_RUN_SCOPED_SESSION_FIELDS` are cleared before each save and
  `_pending_session_fields` are read, not popped — [s], [d] and [r] each save
  the same job (#706, #707). Each of those saves builds its task's entry
  from the memory as the JOB started (`workflow['_task_memory_before']`, set
  by `new_job_flow`'s task page), never from an earlier save of the same job
  (#933): a `[D]` or a guard answer of a path left after a `[d]` leaves
  nothing, while a sync between two real `[D]` jobs still keeps the `[D]`
  answers (`_DELETE_ANSWER_FIELDS`, rc5; the owner's call). The legacy shortcut of `_task_memory` (a config
  with no task memory at all) never applies to a conversion two tasks share
  (`_CONVERSIONS_OF_TWO_TASKS`, #717). A mode-6/7/99 job saves the export
  marker it ran with, even the wrapper's (#720). Menu 9's TIFF distance is
  the last job's only when that job archived TIFFs (#718); its staging folder
  is the next job's (#719). **An adoption without the scan is never saved**
  (decision #8, #813): `adopt_scan` False stays in THIS run's options only —
  not in `last_*`, a preset (v1 or v2) or a task's memory; a session or preset
  saved before that still carries it, and the replay drops it (and says so on
  its panel). `--provenance adopt` itself is still saved.
- **A delete typed in the expert flags is a delete** for every check before
  the HHMM (#725, the owner's call): `_job_deletes(wf)`, `_registry_rule_problem`
  merges it — and every registry option the flags set
  (`_flags_set_options`: the child's own parse, by argparse dest, never the
  spelling: the decoder's `--none` is `force_none`) counts for the
  `conflicts` — the gate `guard_with_delete` (a `--no-overwrite-guard` next to a
  delete is refused; a remembered 'off' is left out by
  `_append_overwrite_guard_flag(deletes=)`), a derivative typed there is
  refused next to a delete by the scripts' own rule (`_flags_derivative_refused`:
  resize/sharpen on every route, a colour conversion everywhere but the
  transcoder's bit-exact route, `_BIT_EXACT_CONVERSIONS` — the wizard's own
  output profile too, #756) or in place, `_lossy_decode_never_deletes` reads
  the format and the depth from the child's parse of the flags (#756), the
  decoder's `--none` like its decode mode, and a
  manifest whose rows cannot all delete is refused (the wizard cannot take a
  flag out of a row, as `_policy_delete` does for [D]). So is
  `DELETE_SOURCE = True` at the top of the child script (decision #9, #821:
  `_script_deletes`, read from the child; `_policy_delete` then sends
  `--delete-source --delete-confirm-off` like [D]). A new check of "does
  this run delete?" uses `_job_deletes`, never `advanced_options` alone.
- **Pre-run refusals live in `_GATE_RULES`** (`_job_gates(menu, wf, path)`,
  paths `common`/`direct`/`manifest`/`preset`), called by
  `execute_workflow`, `_execute_manifest_workflow` and `_run_saved_session`
  where their checks always ran. A new pre-run refusal is a rule there
  (`tests/test_job_gates.py` fails on an inline one); the HHMM and in-place
  confirmations stay in `_confirm_archive_mode`/`_confirm_in_place_replace`.
  The manifest's refusals that need the run's own intermediate state (the
  mode-7 subfolder it derives, the collision scan's output folders) or ask
  a question are `_manifest_step_*` methods, each reached through its
  `_gate_manifest_*` rule (paths `manifest`, `manifest_outputs`,
  `manifest_in_place`, called where each state exists;
  `tests/test_manifest_steps.py` pins each one and the order,
  `tests/test_job_gates.py` that no step is called directly); never an
  inline refusal there either.

## Verification
- **ALWAYS test with hostile paths** (owner's rule, 2026-10-17: "SEMPRE da erro").
  The owner's real library has every one of these, often in one path, as in this invented one:
  `G:\2025\250301_見本公園_花の道_Flowers [FINAL]\01_A\_EXPORT\TIFF16\DSC_0001 (2).tif`
  -- Japanese, `[ ]` brackets, spaces, parentheses, `%`, long paths, sources on
  another drive than `%TEMP%`/the staging folder. Every change that touches a path
  (discovery, cjxl/djxl/magick/exiftool calls, staging, moves, markers, reports)
  gets a REAL test whose fixture path has Japanese characters AND `[ ]` AND a
  space -- an ASCII `tmp_path` alone proves nothing. Known traps: exiftool reads
  its command line in the ANSI code page (Japanese arrives mangled -> argfile with
  `-charset filename=utf8`, `_run_exiftool_argfile`; the argfile's own PATH is
  on that command line too, so `_run_captured` hands an argfile whose path the
  code page cannot hold to exiftool on stdin, `_argfile_via_stdin`, #553); ImageMagick globs `[ ]` and
  formats the name it WRITES like printf (`%d`, `%o`, `%x`: `100%off` became
  `1000ff`, #647) — every path magick writes goes through `_magick_out_path`
  (parity-pinned, four backends), inputs as they are; a test folder ending in
  `%` proves nothing, name it `100%off %d`; a hard link cannot cross drives (a fallback copy must be released
  per file); the 260-character limit (cjxl/djxl cannot open such a path:
  `_long_codec_paths` inside `_run_captured` gives them the `\\?\` prefix,
  #541 — the scripts give ImageMagick no such prefix, though it can open one); exiftool
  format-expands a `%` in the file name given to `-tagsFromFile` and `<=`
  (`5%.tif`, `50%off`: a warning, exit 0, NO metadata copied — #550): pass
  such sources through `_exiftool_source` / `_xmp_block_args`, and never put a
  source's name in a temp file read back with `<=`. The sibling tiff-workflow shipped three such
  bugs on 2026-10-17 because its tests used ASCII paths only.
- After editing any script, run `python -m py_compile` on the changed files.
- **Tests, in three blocks**, each `python -m pytest <below> -n 14 --dist worksteal -q` (fewer
  workers while the owner works; a red test counts when it comes again alone):
  - *quick*, at every change: `tests --quick`, here with `--dist loadfile` (what a file shares is
    made once). What took under a second in the last whole run (`tests/quick.txt`), and the
    guards that read the sources.
  - *by part*, before a commit: `$(python tests/which.py --git)`, the test files your changes
    touch; all of them when it cannot tell (`python tests/which.py --help`).
  - *whole*, before anything that writes into photos is accepted and before a release, for a fault
    between parts is found late without it: `$(python tests/which.py --part window)`, then
    `scripts`, then `tagging` with `-n 3`. Up to 17 GB in `--basetemp`. It notes each test's time
    (`tests/times.txt`), names the 20 longest; `python tests/which.py --make-quick` then.
- **New tests:** (1) Ask the rule where it lives: a function call when one function holds it; a
  real run only for what lives between programs, then one run with many questions. (2) One case
  for each different behaviour; one per script only where the scripts have code of their own.
  (3) A test born from a fault that reached or could reach a photo says so in its first line; it
  is never dropped and never leaves the whole run. (4) A test over 10 s says why; the 20 longest
  are read once a month.
- Most of a run is programs starting, ExifTool first, so three things are done
  once instead of thousands of times (2026-12-23, `tests/conftest.py` and
  `tests/_script_host.py`, which say what each is worth): the scripts'
  bytecode, checked by content (some shells set
  `PYTHONDONTWRITEBYTECODE`, and every start compiled the 18 000 lines of the
  common module; a test that copies the scripts, or starts one through lines of
  its own, takes it along: `copy_scripts`, `keep` and `RUN` of
  `tests/_kept_bytecode.py`); one READY PROCESS per worker for a test file's
  `subprocess.run([sys.executable, <script>, ...])`, which runs each script
  as new modules with its own arguments, environment, folder and streams; and
  the idle ExifTool it hands from run to run, as serve mode does.
  `JXLPHOTO_TESTS_OWN_PROCESS=1` gives every run a process of its own: once
  before each release. A test ABOUT the process, its start or its end takes
  `@pytest.mark.own_process` (or `Popen`, which is never touched). Runs are
  quick now: a test must not count on one taking a second or two — set the
  dates (`_a_minute_passes` in test_crossfix_r127_send_original.py).
- On the owner's machine
  `python` is 3.12 and `py` is 3.13 (`%LOCALAPPDATA%\py.ini`; 3.9–3.15 are
  installed, each with the packages and pytest: `py -3.X -m pytest`) — use
  `python` for the suite, the pre-fix proofs and the battery, and `py -3.13`
  when a change depends on the Python version (#766). A test must be
  safe in parallel: its own `tmp_path`, no fixed temp/home path, no assertion
  on a phrase rich may wrap (conftest sets `COLUMNS=240`; normalise
  whitespace when a long path precedes the phrase).
- Baseline: run the whole suite BEFORE changing anything
  and record the summary — it tells a new failure from an old one or from the
  environment (a codec update). A plan also states the result of its base
  commit. A test that fails at the end is re-run alone against the extracted
  HEAD (`git show HEAD:<file>`).
- The suite and the battery set `JXLPHOTO_LOG_DIR` (conftest / `run()`), so no
  test writes to `Logs\` — an ad-hoc probe script must set it too, or it
  writes there. Both also run with a throwaway `APPDATA`, and so does each
  side of every `tools/side_by_side.py` scenario, empty at its start (since
  rc7: the encoder's cautious ICC cache, `%APPDATA%\jxl-photo\icc-cache`, is
  the toolkit's only `APPDATA` reader; the suite's lossy test encodes filled
  this PC's real cache, and a side found or missed its entry by this PC's
  history), with `PYTHONUSERBASE` pinned so a subprocess keeps the same user
  site. A probe script or a contract test run by hand that encodes lossy
  sets `APPDATA` (or `--icc-cache-dir`) too. Every subprocess call in the four backends goes
  through `_run_captured` except the version probes (`_tool_version`,
  `_warn_if_libjxl_too_old`), `_run_to_memory` (#671, then the decodes of
  round 87 — see "Full-size decodes stay in memory": an output that must
  never reach the disk, read into memory in the calling thread — the same
  no-reader-thread rules; `_run_captured`'s stdout is a temp FILE by design)
  and `_spawn_exiftool_server` (the kept-open ExifTool, v2.31.0, read the same
  way); `tests/test_subprocess_capture.py` enforces it. A child's input goes
  through `_write_stdin` (common), never `subprocess.run(input=...)`: since
  Python 3.13 that starts a writer thread on Windows (#766).
- Prefer verifying real behavior against real photos over reasoning alone — the
  test suite is synthetic/mocked, so codec-path bugs (ICC, bit depth,
  multi-page, channel counts) only show up against actual files.
  `tests/test_audit_round36.py` holds the first real-codec tests (skipped
  when cjxl/djxl/exiftool are absent) — rounds 35/36 found a v2.0.0 data-loss
  bug (XMP markers breaking jbrd reconstruction) and five regressions that
  the whole mocked suite passed. Add a real-codec test for any change that
  touches what exiftool or the codecs write.
- **Never start `py` or the `python` of WindowsApps with another
  LOCALAPPDATA** (2026-12-22): Windows' Python install manager finds no
  runtime there, installs one into it and registers it in
  `HKCU\Software\Python` in place of the owner's. Conftest takes WindowsApps
  off the PATH, sets `PYTHON_MANAGER_AUTOMATIC_INSTALL=false` and fails a run
  that changed the registered Pythons; a script or tool that sets
  LOCALAPPDATA for a child sets that variable too.
- When fixing a bug, prove the new regression test **fails against the pre-fix
  code**, not merely that it passes after. Extract the old file rather than
  stashing:
  ```
  git show HEAD:jxl_photo.py > <tmpdir>/jxl_photo.py   # then run the test there
  git show HEAD:jxl_photo_common.py > <tmpdir>/jxl_photo_common.py   # always with it
  ```
  Do **not** use `git stash` for this: the repo can carry unrelated stashes, and
  a `stash pop` may apply the wrong one and leave a merge conflict.
- **Changing a function's signature** (or adding a keyword argument to a
  call): first `grep -rn "<name>" --include=*.py .` — ignoring `claude/`,
  `PIP/` and `deprecated/` — and list every caller AND every test double
  (`monkeypatch.setattr(..., "<name>", lambda ...)`, `mock.patch`, fake
  classes). A double with a fixed arity breaks on a new keyword even when
  every real call site is fine. New parameters go last, with a default. The
  wrapper imports child functions in-process (resolvers, finders,
  `_validate_export_folder_name`), so a child's signature reaches
  `jxl_photo.py` too. A plan that changes a signature must include this list.
  The same applies to a function's RETURN shape (a tuple gaining a member):
  list every consumer that unpacks it — round 43's #468 crashed every
  JPEG/PNG → JXL `--force-convert` run because one loop unpacked 4 names.
- **Real-photo battery** — `py tools/real_photo_battery.py --fixtures <folder>`
  runs the four scripts as unattended subprocesses on COPIES of real photos
  (16-bit exports, an RGB+IR film scan, JPEGs made from them) and checks the
  files on disk: delete gates (own / foreign / markerless archives),
  confirmations on a closed stdin, markers, exclusions, ICC + pixels against
  an independent djxl decode, multi-page split → reconstruct, in-place group
  replacement and veto, JPEG ↔ JXL bit-exact, and that no run ends in a
  Python traceback. Every check runs inside a HOSTILE folder (Japanese, `[ ]`,
  a space, `%`, another drive than `%TEMP%`; `--ascii-paths` for a plain one
  when telling a path bug from another), plus hostile file names and a path
  past 260 characters. It also runs copies of the owner's four presets
  through `jxl_photo.py --run-preset` (config in a temporary USERPROFILE,
  never theirs) twice, then after a re-export and a renamed event folder, and
  kills the encoder, the in-place recompressor and the transcoder mid-write
  before running them again. Optional fixture folders add the owner's variety:
  `TIFF16_varied` (37 exports, 18 cameras/phones/a film scanner),
  `TIFF_scans_varied` (29 film scans: 8/16-bit gray, no ICC, scanner profiles,
  RGB+IR/alpha 4th sample, 84 MP), `JPEG_varied` (70 JPEG structures — phone
  Ultra HDR, camera MPOs, lab scans, old phones — plus an empty, a truncated
  and non-JPEG files), `silverfast_xmp` (ORIGINAL SilverFast scans:
  its `LSI/` XMP and private tags must round-trip), `TIFF_tagless` (camera
  TIFFs that lost every tag: never a film scan), `TIFF_camera_thumb` (camera
  TIFFs with an unflagged thumbnail page), `TIFF_unsupported` (1-bit, CMYK:
  a clean error) and `PNG_varied` (PNG structures from phones and
  screenshots). ~21 minutes with the default
  `--jobs 4` (independent sections side by side; the memory cap, the Explorer
  thumbnails and the interrupted runs always run alone, after them; ~20 min
  with `--jobs 1`); the report keeps the same checks in the same order. A new
  section that sets `os.environ`, reads the free RAM or depends on timing
  runs "alone" in `main()`'s plan. The scratch folder is deleted on success and
  the report lands in `AI_tools/<YYMMDD>_battery_report.md`. **Run it before
  every release** and after any change to what the codecs/exiftool read or
  write, to a delete gate, to the in-place paths, or to a function's
  signature/return shape — then paste the report into the coder report or the
  review. A new behavior that only a real file can prove gets a new check
  there (and a real-codec pytest when it fits in a few seconds). The fixtures
  are the owner's local photos (ask for the folder, or read
  `JXLPHOTO_FIXTURES`; the layout is in the script's docstring) and are never
  modified.
- **Wizard screens by eye** — `python tools/ui_tour.py [--out FOLDER]` walks
  every screen of `jxl_photo.py` with Rich (24 sessions: menus, every task to
  its review, [a]/[c]/[x]/[d]/[s], Auto Mode, [D], settings, the maintenance
  menus, `setup` and `setup --check` on a JSON copy of the PATH values) in a
  throw-away home and a hostile library folder, and saves each
  screen to `FOLDER/screens/`. Read them after any change to what the wizard
  shows (rc 130 = that session ran out of answers: see where in its file).
- **Refactor proofs: old against new** (none of them touches the repo's
  files; each was proven against a planted change before it was trusted):
  - `python tools/side_by_side.py --ref <rev> [--new WORKTREE|<rev>|<folder>]
    [--quick] [--lane w1|default|both] [--expect FILE]` runs 27 scenarios of
    the four backends on small real fixtures (`--fixtures`/`JXLPHOTO_FIXTURES`)
    with both versions, in the SAME hostile folder restored in between, and
    compares exit codes, `##JXLSUM##`, console and log lines, and the whole
    folder after every step (JXL codestream, boxes and order, every exiftool
    tag, decoded pixels, `checksums.md5`). Only what varies between two runs
    of the same code is masked. `--quick` is 8 scenarios, ~3 min; the full set
    runs at the end of a phase. A scenario meant to write that left the folder
    unchanged is reported (a layout mistake cannot pass as "same": a run
    folder whose name ENDS in `_export` is a marker match).
  - `python tools/wizard_transcripts.py --ref <rev> [--new ...]` types the
    `ui_tour` sessions in both screens (Rich and plain) with both versions and
    compares what was printed, every child command line (the child is not
    run) and the config file.
  - `python tools/move_check.py <rev-before> <rev-after|WORKTREE>` proves a
    commit only MOVED code into new functions: same AST, every origin
    variable the block reads is a parameter, every value the origin reads
    after the call comes back, no `global` lost, no `return` inside the block.
  - `python tools/mutate.py <spec.json>` breaks one thing in a COPY of the
    repo and checks the named tests fail (tiff-workflow's spec format).
- **Run the tool twice and feed it its own output** when testing a sync,
  skip or delete path: the second run over files the toolkit wrote itself is
  where the delete-skipped, provenance and in-place bugs live (the sibling
  tiff-workflow found two of three serious findings of one round that way).

## Editing source safely
- **Bash heredocs eat backslashes**, even with a quoted delimiter
  (`python - <<'PY'`): a Windows path or a regex like `'[\\/]'` can land
  mangled — and the patch may still "succeed". Use the Edit tool for exact
  edits. When a bulk edit needs Python, write the script to a file, `assert
  s.count(old) == N` before replacing, and verify the bytes on disk afterwards.
  (Round 43: a heredoc patch hit `invalid escape sequence '\T'` and silently
  skipped one replacement.)
- **Stage files by name, never `git add -A`**: the repo root carries the
  owner's untracked drafts and test images.

## AI workflow: planner → coder → reviewer
Heavy changes run in three steps, each leaving a document in `AI_tools/`
(gitignored, local only). Names: `YYMMDD_<Tool>_<kind>_<topic>.md`, e.g.
`261002_Claude_plan_exclude-folders.md`, `261002_DeepSeek_report_exclude-folders.md`,
`261003_Claude_review_exclude-folders.md`. Same `<topic>` across the three.

**1. Plan (Claude/Opus).** Literal and complete — the coder must not have to
make a design decision. Every plan states:
- each change as file + function (+ line hint), current behavior → required
  behavior, and WHY;
- every decision already taken (no "either A or B"); out-of-scope items named;
- the signature checklist from *Verification* (every caller and test double)
  when a signature changes;
- the tests to write, which must be real-codec/real-exiftool ones (anything
  touching what exiftool or the codecs read/write), and the exact command
  that proves each one FAILS against the pre-fix code;
- the rules most often broken: settings never hardcoded, fix ALL copies of a
  duplicated helper, docs for every new `--flag`, no `git stash`, no commits;
- acceptance criteria: the commands to run and the results expected.

**2. Code (the coder).** Follow the plan literally. When the
plan is wrong, ambiguous, or the code differs from what it describes: do not
improvise a design — take the most conservative option (fail closed, change
less) and record it. Never commit. Write the report:
- per plan item: done / partly / not done, with the files and functions touched;
- every decision taken that the plan did not dictate, and why;
- every deviation from the plan, and why;
- the commands actually run with their REAL output (pytest summary lines,
  the pre-fix failure proof) — never "tests pass" without the output;
- the real-photo battery's summary line and any failed check, when the change
  is one the *Verification* section says needs it;
- what was NOT verified, and open questions for the reviewer.
Finish by telling the user the report's path.

**3. Review (Claude/Opus).** Read the plan, the report and the full diff;
re-run the tests, the pre-fix proofs and the real-photo battery instead of
trusting the report; write the review with
must-fix / should-fix items and a commit verdict.

## Docs map
Three layers, by reader. One subject has ONE home; the other pages give two
lines and the link. A page of use describes today's version: "since vX" only
where a file an older version wrote behaves differently (then with a link to
known_issues.md or upgrading.md), never a -devN.
- `README.md` — the entrance, for somebody who has never seen the program,
  and about the window first (since v3.0.0): download and first start, what
  each tab is for, what happens to the originals, sizes, where the files open,
  a few lines on the scripts and a SHORT "What's new" for the current release
  ONLY. It does not grow (`tests/test_docs_structure.py`). No earlier
  releases, no release table, no table of contents.
- `docs/README.md` — the way into the docs, three doors: the window, the menu
  and the scripts, developers and the curious. Below them the list "I want to…",
  one line for each task with its link for the window and for the scripts: a new
  function gets its line there. Every page stands in exactly one of three tables:
  the README's, `docs/python.md`'s, or this page's last part
  (`tests/test_docs_structure.py`).
- For a new user: `docs/start.md` (the first conversion, step by step),
  `docs/your_originals.md` (what is read and written, how a file is checked, when
  originals may go), `docs/troubleshooting.md` (when something goes wrong in the
  window). Their limits of words are in `tests/test_docs_structure.py`.
- The window: `docs/window.md` (first start, Photos, History, Settings, known
  limits, where things lie, updating, removing), `docs/window_compare.md`,
  `docs/window_convert.md` (also where the files go, and how much of the
  computer to use), `docs/window_sync.md` (routines, the order, presets, the
  steps file), `docs/window_lists.md`, `docs/window_free_space.md`.
  They call the program "JXL Photo", as the README's title does; `jxl-photo`
  is the files, folders, commands, addresses, marks and the scripts
  (`tests/test_docs_structure.py`). At most 150 lines each, the
  window's own words for its buttons, no word of the code without its meaning.
  `<!-- WAITS: ... -->` marks what a round still open decides,
  `<!-- PICTURE ... -->` where a picture goes and what it shows: none of
  either is left at a release.
- `docs/python.md` — the scripts, from the start (the README's text up to
  v2.31): the features by task, a five-line install, the wizard's quick start,
  one command per script, "Good to know" one line each. The pages for the
  scripts say in one line at their top where the window's side is.
- Entrance: `docs/features.md` (everything it does, by case, one or two lines
  each: a new feature gets its line there), `docs/install.md` (the Python
  install; the "Tested with" line is checked by a test), `docs/why_jxl.md`
  ("Sizes and quality", for everybody, at most 700 words: one number a cell,
  measurements go to file_sizes.md), `docs/distances.md` (its pictures, at most
  820 words), `docs/two_choices.md` (what to export and which distance, for people
  who read nothing else: at most 510 words, no word of the scripts; the two
  pictures of "what to export" live only there), `docs/film_scans.md` (why scans are
  kept without loss). These last three are there in Portuguese and Japanese too.
- Use: `docs/README_jxl_tools.md` (the wizard; every flag of jxl_photo.py),
  `docs/guide_archive_tiffs.md`, `docs/guide_jpeg_archive.md`,
  `docs/guide_copies.md`, `docs/guide_delete_safely.md` (the ONE place that
  says what each conversion proves before a delete and what is never
  deleted: a new delete gate or keep reason adds its line there),
  `docs/README_manifest.md` (the CSV: do not re-document columns elsewhere),
  `docs/automation.md` (presets without the menu, Task Scheduler, exit codes
  of every script, logs, environment variables, --summary-json, --serve),
  `docs/messages.md` (what a script said, viewers, colours, refused or kept files).
- Reference: `docs/settings.md` (every setting and flag with its default, by
  theme; `tests/test_settings_doc.py` checks names, defaults, scripts,
  overlay/safety and flags against the code, `tools/settings_doc.py
  --skeleton` prints the mechanical columns and `--check` the same check by
  hand: a new setting or flag gets its row in the same change),
  `docs/modes.md` (modes 0-8, modes 6/7, --exclude-folders: once), the four
  `docs/README_jxl_*.md` (per script: the Settings table, the Options tables,
  the rules only that script has; every `--flag` must appear,
  `tests/test_docs_cover_the_flags.py`), `docs/speed_and_checks.md` (what
  can be turned off, the measured gain with its source, the risk; no number
  without a source), `docs/behavior_and_limitations.md` (defaults and limits;
  the heading "Renamed folders and the overwrite guard" is printed by every
  released version: never rename it), `docs/metadata_written.md` (every field
  written into a photo; `tests/test_metadata_doc.py`).
- Background: `docs/file_sizes.md` (all the measurements, grain first; the
  README's and why_jxl.md's size tables are its summary: update the three
  together),
  `docs/performance.md` (SHORT on purpose: only a new idea or a new headline
  number changes it), `docs/developers/performance_details.md` (a speed or memory change
  adds its row and paragraph there), `docs/design_notes.md` (why it works
  this way: a design decision goes there, never into a guide or a reference
  page), `docs/jxl_color_internals.md`, `docs/without_jxl_photo.md` (the TIFFs back with
  free tools), `docs/related_projects.md`. The window's code, module by module:
  `gui/README.md`.
- Records, only added to: `docs/whats_new.md`, `docs/upgrading.md`,
  `docs/known_issues.md`, `docs/developers/version_history.md`,
  `docs/developers/bug_tracking_since_v1.0.md`, `docs/developers/bug_tracking_archive.md`,
  `docs/developers/prerelease_archive.md` (their rules, below, are unchanged);
  `docs/developers/new_features_since_v1.0.md` and `docs/developers/code_quality_refactoring.md`
  are frozen (no new entries).
- `docs/developers/` — the pages only a developer needs; its `README.md` is their index:
  a new page there gets its line in it (`tests/test_docs_structure.py`).
  `docs/version_history.md` and `docs/bug_tracking_since_v1.0.md` are two short pages
  that lead there: other repositories link to these addresses.
- Headings a record, the code or a test links to are listed in
  AI_tools/261201_Fable_plan_docs-architecture.md, section 5.2: keep their
  text. Never the owner's folders, shoots or presets in any page.
- `docs/RELEASE_v*.md` — gitignored; local drafts for GitHub Releases.
- `docs/whats_new.md` — the short "What's new" of every recent release,
  newest first, with the at-a-glance table of the releases at its end. Each release
  adds its section at the top (the same bullets as the README's) and one row at
  the top of that table, whose name leads to the section; the README's own
  section is replaced, never appended to
- `docs/upgrading.md` — what to check when upgrading, newest first (one
  section per release that changed an existing command line's behaviour)
- `docs/known_issues.md` — only the bugs that changed FILES the toolkit
  wrote: which versions, how to find those files (an ExifTool `-if` on the
  `xmpMM:History` version, tested on a real master) and what to do. A fix of
  such a bug adds its entry at the top in the same change; everything else
  stays in the bug tracker only
- `docs/developers/bug_tracking_since_v1.0.md` — every fix since v1.0, newest round
  first (bugs #1–#171 in their original format: `docs/developers/bug_tracking_archive.md`).
  A new bug takes the header's "Next free number" (then bump it), goes in its
  round's table, and the round's row in the index table is updated;
  `tests/test_bug_tracker_numbers.py` fails on a reused number, a stale next
  number, an out-of-order round or a stale index row
- `docs/developers/version_history.md` — detailed notes for EVERY release, the current
  one included, plus the full release table (the README keeps the last few
  rows)
- `docs/developers/prerelease_archive.md` — the notes of the GitHub pre-releases whose
  release pages were removed (the owner's call, 2026-11-23: too many
  pre-releases), as published, with the tag, the commit and the date. A later
  clean-up adds its releases there FIRST (from the API's JSON, kept in
  `AI_tools/`), then deletes the pages with `gh release delete <tag> --yes`
  (never `--cleanup-tag`: the git tags stay), sparing any release with a
  reaction and the current test release

## Releases
- Stable tags: `vX.Y.Z` (e.g. `v1.7.1`); test releases (GitHub
  pre-releases): `vX.Y.Z-rcN` since v2.30.1-rc1, `vX.Y.Z-betaN` for v3.0.0's
  — `TOOLKIT_VERSION` carries
  the suffix, and it is what every file converted with that release records
  in its history, so `vX.Y.Z` stays for the final and each edited test
  release takes the next `-rcN`. The older `vX.Y.Z_betaN` tags stay as they
  are; the wizard's update check (`_version_key`) reads all three and offers
  none of them. The Windows program hears of a 2.x when `jxl-photo-exe` has it,
  of 3.0.0 on from `jxl-photo` itself (`_latest_release_for_this_copy`).
  **A beta or an rc is always published with GitHub's "pre-release" ticked**:
  without it a v3.0.0 beta is GitHub's "latest release", and the Windows
  program then reads it, says nothing (it never offers a test version) and
  misses a newer 2.x in `jxl-photo-exe`.
- **Development versions `vX.Y.Z-devN` (since 2.31.1-dev1, the owner's call,
  2026-11-27):** commits that run from this repo (photo-backup's backups do)
  and from `jxl-photo_LOCAL` between releases. A git tag only — no GitHub
  release, no exe, no release notes, the README keeps the published version;
  `docs/developers/version_history.md` gets a short "not published" section (the version
  test needs it). Any change to what a conversion runs — even one meant to
  write the same bytes — takes the next `-devN` before it runs anywhere; only
  screen, log, count and install changes keep the number. `-rcN` stays for a
  published test release.
- **Tone of release notes and the README's "What's new": calm and short.**
  Most fixes close rare edge cases (an unusual combination, an interrupted
  run, a scanner profile): say that — "closes edge cases", "hardening" — and
  never headline a fix with "lost files" / "destroyed the archive" when it
  took an unusual setup to happen. Lead with what the user will notice and
  whether they need to do anything; the mechanism, reproductions and numbers
  belong in `docs/developers/version_history.md` and the bug tracker. An action the
  user really must take goes in `docs/upgrading.md` and gets one clear line
  in the notes. Doc housekeeping (a shorter README, pages moved or split) is
  not a change to announce: it stays out of the release notes, the README's
  "What's new" and the release tables — one plain line in
  `docs/developers/version_history.md` at most.
- **The release notes' first line points to the Windows program** (owner's
  rule, 2026-11-08): `> **Windows program, no Python needed:**
  [jxl-photo-exe](https://github.com/rsilvabr/jxl-photo-exe/releases/latest)
  — …`; the README says it right under "Current version" too.
- **A final's notes compare it with the previous FINAL release, never with
  its last test release** (owner's rule, 2026-11-23): the GitHub notes, the
  README's "What's new", `whats_new.md` and the final's `version_history.md`
  section say what changed since the last stable release (the rc sections
  keep the per-test detail). A final's code is its last rc's, with the
  version number only; it is still verified on real photos against the
  previous final (old × new on the same copies) before it is tagged.
- **Every release bumps `TOOLKIT_VERSION` in ALL FIVE scripts and in
  `jxl_photo_common.py`** (each script refuses a common module of another
  version), even when only one changed, to the version of the newest
  `docs/developers/version_history.md` section — `tests/test_toolkit_version.py`
  fails until they match.
- Commits carry the repo owner's authorship only — **no `Co-Authored-By` or
  `Claude-Session` trailers** (AI assistance is credited in the README's
  Acknowledgments instead, and more than one assistant is used).
- **Every STABLE jxl-photo release updates jxl-photo-exe too** (owner's rule,
  2026-10-22; since 2026-11-20 a test release `-rcN` gets no exe, the owner's
  call: its notes still point to the latest stable exe), in the sibling repo
  `../jxl-photo-exe`: `JXLPHOTO_TAG` in its
  `build.py` set to the new tag and `PACKAGE_REVISION` back to 1, its README
  "Current version" line and `docs/version_history.md`, then a tag
  `vX.Y.Z-exe1`: GitHub Actions builds the zip with a build attestation and
  creates a DRAFT release; `python tests/battery_on_exe.py --app <that zip,
  extracted>` (runs the program from a hostile folder; must pass) before it is
  published (regular releases since v2.16.0-exe2, built by GitHub since
  v2.16.2-exe1; jxl-thumb's releases are built the same way). A change
  to jxl-thumb that the exe bundles (its `TOOLS["jxl-thumb"]` URL + SHA-256)
  goes in the same way, and `_SETUP_TESTED_TOOLS` in `jxl_photo.py` when the
  exe's TOOLS change.

## Pending list
The owner keeps one list of everything still pending, across all repos, in
`../PENDENCIAS.md` (the folder above this repo, outside git, in Portuguese).
Read it when asked what is left to do. When work here finishes an item, leaves
something for later, or waits on a decision from the owner, update that file in
the same session: remove what is done, add what is new. It is private: never
copy its contents into tracked files, commits or release notes.

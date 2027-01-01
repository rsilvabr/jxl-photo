# Bug Tracking Since v1.0

← [JXL Photo](../../README.md) · [All pages](../README.md) · [For developers](README.md)

*A technical page, for looking something up. You don't need it to use JXL Photo: [the guide to the window](../window.md) is enough.*

Every bug fixed since v1.0, one numbered row each, newest round first. Bugs
#1–#171 (v1.0 up to the first part of the v1.8.1 audit) keep their original
long-form write-ups in [bug_tracking_archive.md](bug_tracking_archive.md).
New features and behaviour changes are in
[new_features_since_v1.0.md](new_features_since_v1.0.md); release notes in
[version_history.md](version_history.md).

**Numbering.** One sequence for the whole project, shared with the archive: a
new bug takes the next free number, and a number is never reused.
**Next free number: #1148.** `tests/test_bug_tracker_numbers.py` fails
on a repeated number, a stale "next free" line, or sections out of date order.
#14 (an improvement, not a bug) and #78 have no row. #481–#495 are the fifteen entries that had been
numbered #195–#209 a second time (Post-v1.8.1, v1.8.3 and the first
v1.9.0_beta2 row) and were renumbered on 2026-10-07 — each of those sections
says so. #586–#599 were set aside for round 70, which was worked on in
parallel with round 71, and stay unused. #677–#678 were set aside in round 87
for two proposals that were not done (the recompressor's second temp file,
cjxl's output in memory) and stay unused.

**Bugs that never shipped are here too.** A bug introduced by a commit and
caught before the next release (by the suite, the real-photo battery or a
review) gets its own number like any other; its row says "never
released". A review fix that only completes the fix of a numbered bug
stays under that number ("review M1, E-C #575").

**Rounds are not releases.** A round is one audit or fix batch; the *Shipped
in* column says which release carried it. The version numbers some rounds
carried while in progress (v1.9.2, v1.9.3, v1.9.4, v1.10.1, v1.10.2, v1.10.3)
were never tagged and never shipped.

| Round / release | Date | Shipped in | Bugs |
|---|---|---|---|
| [v3.0.0-beta1 — photos above some 178 megapixels](#v300-beta1--photos-above-some-178-megapixels-2026-12-25) | 2026-12-25 | v3.0.0-beta1 | #1147 (1) |
| [Round-132 — a doubled XMP property, an orientation of 0](#round-132--a-doubled-xmp-property-an-orientation-of-0-2026-12-23) | 2026-12-23 | v3.0.0-beta1 | #1145–#1146 (2) |
| [Round-131 — which programs run](#round-131--which-programs-run-2026-12-23) | 2026-12-23 | v2.31.3-dev6 (not published), v2.31.3 | #1140–#1144 (5) |
| [Round-130 — another photo under an existing name, and the worst part of a picture](#round-130--another-photo-under-an-existing-name-and-the-worst-part-of-a-picture-2026-12-23) | 2026-12-23 | v2.31.3-dev4, v2.31.3-dev5 (not published), v2.31.3 | #1126–#1139 (14) |
| [Round-129 — SilverFast's maker note carried as bytes, and seven neighbours](#round-129--silverfasts-maker-note-carried-as-bytes-and-seven-neighbours-2026-12-22) | 2026-12-22 | v2.31.3-dev3 (not published), v2.31.3 | #1118–#1125 (8) |
| [Round-128 — a copy never replaces its master, and photos saved during a run](#round-128--a-copy-never-replaces-its-master-and-photos-saved-during-a-run-2026-12-22) | 2026-12-22 | v2.31.3-dev1, v2.31.3-dev2 (not published), v2.31.3 | #1111–#1117 (7) |
| [Round-setup — the setup's ExifTool download](#round-setup--the-setups-exiftool-download-2026-12-20) | 2026-12-20 | v2.31.2 | #1110 (1) |
| [Round-dev8 — the minors of round M2's check, before v2.31.2](#round-dev8--the-minors-of-round-m2s-check-before-v2312-2026-12-20) | 2026-12-20 | v2.31.2-dev8 (not published), v2.31.2 | #1104–#1109 (6) |
| [Round-M2 — the minors of round M1, and the wizard asks copy or move](#round-m2--the-minors-of-round-m1-and-the-wizard-asks-copy-or-move-2026-12-19) | 2026-12-19 | v2.31.2-dev7 (not published), v2.31.2 | #1100–#1103 (4) |
| [Round-M1 — move the original](#round-m1--move-the-original-2026-12-19) | 2026-12-19 | v2.31.2-dev6 (not published), v2.31.2 | #1099 (1) |
| [Round-127 — send the original when the JXL is not perfect](#round-127--send-the-original-when-the-jxl-is-not-perfect-2026-12-18) | 2026-12-18 | v2.31.2-dev3, v2.31.2-dev4, v2.31.2-dev5 (not published), v2.31.2 | #1043–#1098 (56) |
| [Round-126 — the list of every photo that did not become a perfect JXL](#round-126--the-list-of-every-photo-that-did-not-become-a-perfect-jxl-2026-12-18) | 2026-12-18 | v2.31.2-dev2 (not published), v2.31.2 | #1022–#1042 (21) |
| [Round-125 — the review of rounds 113–124](#round-125--the-review-of-rounds-113124-2026-12-18) | 2026-12-18 | v2.31.2-dev1 (not published), v2.31.2 | #1014–#1021 (8) |
| [Round-124 — the metadata check decides](#round-124--the-metadata-check-decides-2026-12-09) | 2026-12-09 | v2.31.1-dev24 (not published), v2.31.1 | #995–#1013 (19) |
| [Round-122/123 — counters, fail-open leftovers and a PNG's chunks](#round-122123--counters-fail-open-leftovers-and-a-pngs-chunks-2026-12-09) | 2026-12-09 | v2.31.1-dev23 (not published), v2.31.1 | #978–#994 (17) |
| [Round-121 — the transcoder writes EXIF and XMP as stored](#round-121--the-transcoder-writes-exif-and-xmp-as-stored-2026-12-09) | 2026-12-09 | v2.31.1-dev22 (not published), v2.31.1 | #972–#977 (6) |
| [Round-120 — the recompressor writes the master's EXIF as stored](#round-120--the-recompressor-writes-the-masters-exif-as-stored-2026-12-08) | 2026-12-08 | v2.31.1-dev21 (not published), v2.31.1 | #971 (1) |
| [Round-119 — the decoder writes each page's EXIF as stored](#round-119--the-decoder-writes-each-pages-exif-as-stored-2026-12-08) | 2026-12-08 | v2.31.1-dev20 (not published), v2.31.1 | #961–#970 (10) |
| [Round-118 — the encoder writes the TIFF's EXIF as stored](#round-118--the-encoder-writes-the-tiffs-exif-as-stored-2026-12-08) | 2026-12-08 | v2.31.1-dev19 (not published), v2.31.1 | #955–#960 (6) |
| [Round-117 — every output read back: the metadata check, report mode](#round-117--every-output-read-back-the-metadata-check-report-mode-2026-12-08) | 2026-12-08 | v2.31.1-dev18 (not published), v2.31.1 | #954 (1) |
| [Round-116 — what a conversion leaves out is said per file and keeps the source](#round-116--what-a-conversion-leaves-out-is-said-per-file-and-keeps-the-source-2026-12-08) | 2026-12-08 | v2.31.1-dev17 (not published), v2.31.1 | #948–#953 (6) |
| [Round-115 — the master's integrity record, and the sBIT tolerance](#round-115--the-masters-integrity-record-and-the-sbit-tolerance-2026-12-08) | 2026-12-08 | v2.31.1-dev16 (not published), v2.31.1 | #946–#947 (2) |
| [Round-114 — damaged JPEGs and PNGs in the transcoder, and the pixels before its deletes](#round-114--damaged-jpegs-and-pngs-in-the-transcoder-and-the-pixels-before-its-deletes-2026-12-07) | 2026-12-07 | v2.31.1-dev15 (not published), v2.31.1 | #942–#945 (4) |
| [Round-113 — damaged TIFFs at the encoder's input and the decoder's output](#round-113--damaged-tiffs-at-the-encoders-input-and-the-decoders-output-2026-12-07) | 2026-12-07 | v2.31.1-dev14 (not published), v2.31.1 | #937–#941 (5) |
| [Round-112 — a profile libjxl refuses, a missing transcoder input, the convert folder's setting (no new version)](#round-112--a-profile-libjxl-refuses-a-missing-transcoder-input-the-convert-folders-setting-no-new-version-2026-12-01) | 2026-12-01 | v2.31.1-dev13 (not published; no new version), v2.31.1 | #934–#936 (3) |
| [Round-111 — the wizard's task memory keeps nothing of a delete step left after a dry run (no new version)](#round-111--the-wizards-task-memory-keeps-nothing-of-a-delete-step-left-after-a-dry-run-no-new-version-2026-12-01) | 2026-12-01 | v2.31.1-dev13 (not published; no new version), v2.31.1 | #933 (1) |
| [Round-110 — the wizard's count says where the recovered-copy proof is (no new version)](#round-110--the-wizards-count-says-where-the-recovered-copy-proof-is-no-new-version-2026-12-01) | 2026-12-01 | v2.31.1-dev13 (not published; no new version), v2.31.1 | #932 (1) |
| [Round-109 — messages, the setup and the tests (no new version)](#round-109--messages-the-setup-and-the-tests-no-new-version-2026-12-01) | 2026-12-01 | v2.31.1-dev13 (not published; no new version), v2.31.1 | #916–#931 (16) |
| [Round-108 — a recovered copy proven by its content](#round-108--a-recovered-copy-proven-by-its-content-2026-12-01) | 2026-12-01 | v2.31.1-dev13 (not published), v2.31.1 | #915 (1) |
| [Round-107 — paths, the tools' own folders, small exit codes, the wizard](#round-107--paths-the-tools-own-folders-small-exit-codes-the-wizard-2026-12-01) | 2026-12-01 | v2.31.1-dev12 (not published), v2.31.1 | #897–#914 (18) |
| [Round-106 — gates, deletes, overwrites and what photo-backup reads](#round-106--gates-deletes-overwrites-and-what-photo-backup-reads-2026-12-01) | 2026-12-01 | v2.31.1-dev11 (not published), v2.31.1 | #877–#896 (20) |
| [Round-105 — exports and lineage: what the transcoder and the recompressor write](#round-105--exports-and-lineage-what-the-transcoder-and-the-recompressor-write-2026-11-30) | 2026-11-30 | v2.31.1-dev10 (not published), v2.31.1 | #864–#876 (13) |
| [Round-104 — the TIFF that comes back is the TIFF that went in](#round-104--the-tiff-that-comes-back-is-the-tiff-that-went-in-2026-11-30) | 2026-11-30 | v2.31.1-dev9 (not published), v2.31.1 | #849–#863 (15) |
| [Round-103 — the wizard says and sends what the script does](#round-103--the-wizard-says-and-sends-what-the-script-does-2026-11-30) | 2026-11-30 | v2.31.1-dev8 (not published), v2.31.1 | #813–#848 (36) |
| [Round-102 — only a faithful copy proves an archive; a file of another origin is not written over](#round-102--only-a-faithful-copy-proves-an-archive-a-file-of-another-origin-is-not-written-over-2026-11-30) | 2026-11-30 | v2.31.1-dev7 (not published), v2.31.1 | #799–#812 (14) |
| [Round-101 — the file a gate judged, checked again before it acts](#round-101--the-file-a-gate-judged-checked-again-before-it-acts-2026-11-30) | 2026-11-30 | v2.31.1-dev6 (not published), v2.31.1 | #788–#798 (11) |
| [Round-100 — an XMP ExifTool could not parse read as "no tag"](#round-100--an-xmp-exiftool-could-not-parse-read-as-no-tag-2026-11-30) | 2026-11-30 | v2.31.1-dev5 (not published), v2.31.1 | #780–#787 (8) |
| [Round-99 — a file that could not be read was taken for one without a record](#round-99--a-file-that-could-not-be-read-was-taken-for-one-without-a-record-2026-11-30) | 2026-11-30 | v2.31.1-dev4 (not published), v2.31.1 | #770–#779 (10) |
| [Round-98 — a Ctrl+C reached the tools; an edited export was written over](#round-98--a-ctrlc-reached-the-tools-an-edited-export-was-written-over-2026-11-27) | 2026-11-27 | v2.31.1-dev2 (not published), v2.31.1 | #767–#769 (3) |
| [Round-97 — Python 3.13's thread for a child's input](#round-97--python-313s-thread-for-a-childs-input-2026-11-27) | 2026-11-27 | v2.31.1-dev1 (not published), v2.31.1 | #766 (1) |
| [Round-96 — the recompressor's counts in the manifest table](#round-96--the-recompressors-counts-in-the-manifest-table-2026-11-26) | 2026-11-26 | v2.31.1-dev1 (not published), v2.31.1 | #765 (1) |
| [Round-95 — the sibling-rule sweep of rc7](#round-95--the-sibling-rule-sweep-of-rc7-2026-11-23) | 2026-11-23 | v2.31.0-rc8 | #746–#764 (19) |
| [Round-94 — the targeted review, after rc6](#round-94--the-targeted-review-after-rc6-2026-11-22) | 2026-11-22 | v2.31.0-rc7 | #729–#745 (17) |
| [Round-93 — the second sweep, after rc5](#round-93--the-second-sweep-after-rc5-2026-11-22) | 2026-11-22 | v2.31.0-rc6 | #712–#728 (17) |
| [Round-92 — the full sweep of rc4](#round-92--the-full-sweep-of-rc4-2026-11-22) | 2026-11-22 | v2.31.0-rc5 | #690–#711 (22) |
| [Round-91 — error messages on one line, a long TMP](#round-91--error-messages-on-one-line-a-long-tmp-2026-11-22) | 2026-11-22 | v2.31.0-rc4 | #688–#689 (2) |
| [Round-90 — EXIF values, the generated sRGB, files ExifTool could not open](#round-90--exif-values-the-generated-srgb-files-exiftool-could-not-open-2026-11-21) | 2026-11-21 | v2.31.0-rc3 | #684–#687 (4) |
| [Round-89 — the review before v2.30.2](#round-89--the-review-before-v2302-2026-11-15) | 2026-11-15 | v2.30.2 | #683 (1) |
| [Round-88 — the decoder's empty clean-ups](#round-88--the-decoders-empty-clean-ups-2026-11-15) | 2026-11-15 | v2.30.2 | #682 (1) |
| [Round-87 — what each step writes and reads on disk](#round-87--what-each-step-writes-and-reads-on-disk-2026-11-14) | 2026-11-14 | v2.30.2-rc2 | #672–#676, #679–#681 (8) |
| [Round-86 — the Explorer thumbnail's decode in memory](#round-86--the-explorer-thumbnails-decode-in-memory-2026-11-14) | 2026-11-14 | v2.30.2-rc1 | #671 (1) |
| [Round-85 — libjxl 0.13: JPEG archives and alpha channels](#round-85--libjxl-013-jpeg-archives-and-alpha-channels-2026-11-14) | 2026-11-14 | v2.30.1-rc2 | #669–#670 (2) |
| [Round-84 — the independent review of v2.30.0](#round-84--the-independent-review-of-v2300-2026-11-13) | 2026-11-13 | v2.30.1-rc1 | #663–#668 (6) |
| [Round-83 — where each output goes: the wizard asks the scripts](#round-83--where-each-output-goes-the-wizard-asks-the-scripts-2026-11-13) | 2026-11-13 | v2.30.0 | #655–#662 (8) |
| [Round-82 — the review of the Python refactor](#round-82--the-review-of-the-python-refactor-2026-11-13) | 2026-11-13 | v2.30.0_beta1 | #652–#654 (3) |
| [Round-81 — the Python refactor](#round-81--the-python-refactor-2026-11-13) | 2026-11-13 | v2.29.1 | #648–#651 (4) |
| [Round-80 — what the sweep left to decide](#round-80--what-the-sweep-left-to-decide-2026-11-11) | 2026-11-11 | v2.28.0 | #642–#647 (6) |
| [Round-79 — real files the fixtures did not have](#round-79--real-files-the-fixtures-did-not-have-2026-11-11) | 2026-11-11 | v2.27.1 | #641 (1) |
| [Round-78 — the 261111 plan](#round-78--the-261111-plan-2026-11-11) | 2026-11-11 | v2.27.0 | #638–#640 (3) |
| [Round-77 — the should-fix list of the v2.26.0 review](#round-77--the-should-fix-list-of-the-v2260-review-2026-11-10) | 2026-11-10 | v2.26.1 | #636–#637 (2) |
| [Round-76 — what stayed open after v2.25.3](#round-76--what-stayed-open-after-v2253-2026-11-10) | 2026-11-10 | v2.26.0 | #630–#635 (6) |
| [Round-75 — the 261110 bug sweep](#round-75--the-261110-bug-sweep-2026-11-10) | 2026-11-10 | v2.25.3 | #620–#629 (10) |
| [Round-74 — two runs writing one output, a same-named camera file, a power cut after a delete](#round-74--two-runs-writing-one-output-a-same-named-camera-file-a-power-cut-after-a-delete-2026-11-10) | 2026-11-10 | v2.25.2 | #615–#619 (5) |
| [Round-73 — a TEMP_DIR that does not exist](#round-73--a-temp_dir-that-does-not-exist-2026-11-08) | 2026-11-08 | v2.25.1 | #613–#614 (2) |
| [Round-72 — the wizard's screens read in a real console](#round-72--the-wizards-screens-read-in-a-real-console-2026-11-05) | 2026-11-05 | v2.23.0 | #608–#612 (5) |
| [Round-71 — delivery B of the wrapper redesign](#round-71--delivery-b-of-the-wrapper-redesign-2026-11-04) | 2026-11-04 | v2.22.0 | #600–#607 (8) |
| [Round-70 — what the 261103 audit left open](#round-70--what-the-261103-audit-left-open-2026-11-03) | 2026-11-03 | v2.21.0 | #568–#585 (18) |
| [Round-69 — the 261103 full-repo audit](#round-69--the-261103-full-repo-audit-2026-11-03) | 2026-11-03 | v2.20.0 | #563–#567 (5) |
| [Round-68 — the EXIF of JPEG → JXL files in IrfanView](#round-68--the-exif-of-jpeg--jxl-files-in-irfanview-2026-11-03) | 2026-11-03 | v2.19.2 | #562 (1) |
| [Round-67 — EXIF hidden from IrfanView](#round-67--exif-hidden-from-irfanview-2026-11-02) | 2026-11-02 | v2.19.1 | #561 (1) |
| [Round-66 — leftover split pages, a temp folder exiftool cannot name, lossless JPEG archives without their checksum line, in-place edits racing another run](#round-66--leftover-split-pages-a-temp-folder-exiftool-cannot-name-lossless-jpeg-archives-without-their-checksum-line-in-place-edits-racing-another-run-2026-10-29) | 2026-10-29 | v2.18.0_beta1 | #551–#560 (10) |
| [Round-65 — a '%' in a file name](#round-65--a--in-a-file-name-2026-10-24) | 2026-10-24 | v2.17.0 | #550 (1) |
| [Round-64 — film scans and their scanner software](#round-64--film-scans-and-their-scanner-software-2026-10-23) | 2026-10-23 | v2.17.0_beta1 | #548–#549 (2) |
| [Round-63 — the checksum lock under contention](#round-63--the-checksum-lock-under-contention-2026-10-23) | 2026-10-23 | v2.16.2 | #547 (1) |
| [Round-62 — a temp left by a killed run](#round-62--a-temp-left-by-a-killed-run-2026-10-23) | 2026-10-23 | v2.16.1 | #546 (1) |
| [Round-61 — the wizard in a real console](#round-61--the-wizard-in-a-real-console-2026-10-22) | 2026-10-22 | v2.16.0 | #544–#545 (2) |
| [Round-60 — the wrapper's presets end to end, runs killed mid-write](#round-60--the-wrappers-presets-end-to-end-runs-killed-mid-write-2026-10-22) | 2026-10-22 | v2.15.2 | #543 (1) |
| [Round-59 — hostile paths, long paths and the deleting auto mode](#round-59--hostile-paths-long-paths-and-the-deleting-auto-mode-2026-10-22) | 2026-10-22 | v2.15.2 | #541–#542 (2) |
| [Round-58 — stale archives and in-place races](#round-58--stale-archives-and-in-place-races-2026-10-17) | 2026-10-17 | v2.15.1 | #539–#540 (2) |
| [Round-57 — the wrapper's last literal fallbacks](#round-57--the-wrappers-last-literal-fallbacks-2026-10-16) | 2026-10-16 | v2.15.0 | #538 (1) |
| [Round-56 — planning-time exiftool batches on a slow disk](#round-56--planning-time-exiftool-batches-on-a-slow-disk-2026-10-16) | 2026-10-16 | v2.15.0 | #537 (1) |
| [Round-55 — the overwrite guard and `--provenance`](#round-55--the-overwrite-guard-and---provenance-2026-10-13) | 2026-10-13 | v2.14.0 | #532–#536 (5) |
| [Round-54 — the recompressor doubled the lists it appended to](#round-54--the-recompressor-doubled-the-lists-it-appended-to-2026-10-13) | 2026-10-13 | v2.13.0 | #531 (1) |
| [Round-53 — one provenance pair in the transcoder's outputs](#round-53--one-provenance-pair-in-the-transcoders-outputs-2026-10-11) | 2026-10-11 | v2.11.0 | #530 (1) |
| [Round-52 — the recompressor's `--output-icc` is reset between runs](#round-52--the-recompressors---output-icc-is-reset-between-runs-2026-10-10) | 2026-10-10 | v2.9.0 | #529 (1) |
| [Round-51 — the wizard's defaults are the scripts' settings](#round-51--the-wizards-defaults-are-the-scripts-settings-2026-10-09) | 2026-10-09 | v2.8.2 | #528 (1) |
| [Round-50 — what the 261008 audit left open](#round-50--what-the-261008-audit-left-open-2026-10-08) | 2026-10-08 | v2.8.1 | #521–#527 (7) |
| [Round-49 — the 261008 audit](#round-49--the-261008-audit-2026-10-08) | 2026-10-08 | v2.8.0 | #496–#520 (25) |
| [Round-48 — what `--buffering 1` really costs](#round-48--what---buffering-1-really-costs-2026-10-06) | 2026-10-06 | v2.8.0 | #480 (1) |
| [Round-47 — per-file exiftool timeouts, planning progress](#round-47--per-file-exiftool-timeouts-planning-progress-2026-10-06) | 2026-10-06 | v2.7.0 | #478–#479 (2) |
| [Round-46 — the recompressor's silent planning phase](#round-46--the-recompressors-silent-planning-phase-2026-10-05) | 2026-10-05 | v2.6.2 | #477 (1) |
| [Round-45 — subprocess without reader threads, the ignore-mode page size, logs out of the repository](#round-45--subprocess-without-reader-threads-the-ignore-mode-page-size-logs-out-of-the-repository-2026-10-05) | 2026-10-05 | v2.6.1 | #473–#476 (4) |
| [Round-44 — memory](#round-44--memory-2026-10-04) | 2026-10-04 | v2.6.0 | #470–#472 (3) |
| [Round-43 — the 261001 audit](#round-43--the-261001-audit-2026-10-01) | 2026-10-01 | v2.5.0 | #439–#469 (31) |
| [Round-42 - the lossy ICC-blob decode](#round-42---the-lossy-icc-blob-decode-2026-09-26) | 2026-09-26 | v2.3.0 | #437–#438 (2) |
| [Round-41 — resize/sharpen round](#round-41--resizesharpen-round-2026-09-25) | 2026-09-25 | v2.3.0 | #436 (1) |
| [v2.2.0 — the distance floor is per cjxl version](#v220--the-distance-floor-is-per-cjxl-version-2026-09-24) | 2026-09-24 | v2.2.0 | #435 (1) |
| [Round-40 audit](#round-40-audit-2026-09-23) | 2026-09-23 | v2.2.0 | #419–#434 (16) |
| [Round-39 audit](#round-39-audit-2026-09-21) | 2026-09-21 | v2.2.0 | #385–#418 (34) |
| [Round-38 audit](#round-38-audit-2026-09-21) | 2026-09-21 | v2.2.0 | #357–#384 (28) |
| [Round-37 audit](#round-37-audit-2026-09-20) | 2026-09-20 | v2.1.1_beta1, v2.2.0 | #347–#356 (10) |
| [Round-36 audit](#round-36-audit-2026-09-19) | 2026-09-19 | v2.1.0 | #339–#346 (8) |
| [Round-35 audit](#round-35-audit-2026-09-18) | 2026-09-18 | v2.1.0 | #323–#338 (16) |
| [Round-34 audit](#round-34-audit-2026-08-23) | 2026-08-23 | v2.0.3 | #319–#322 (4) |
| [Round-33 audit](#round-33-audit-2026-08-23) | 2026-08-23 | v2.0.3 | #314–#318 (5) |
| [Round-32 audit](#round-32-audit-2026-08-19) | 2026-08-19 | v2.0.3 | #313 (1) |
| [Round-31 audit](#round-31-audit-2026-08-19) | 2026-08-19 | v2.0.2 | #303–#312 (10) |
| [Round-30 audit](#round-30-audit-2026-08-13) | 2026-08-13 | v2.0.1 | #297–#302 (6) |
| [Round-29 audit](#round-29-audit-2026-08-08) | 2026-08-08 | v2.0.0 | #277–#296 (20) |
| [Round-28 audit](#round-28-audit-2026-08-07) | 2026-08-07 | v2.0.0 | #271–#276 (6) |
| [Round-27 audit](#round-27-audit-2026-08-07) | 2026-08-07 | v2.0.0 | #266–#270 (5) |
| [Round-26 audit](#round-26-audit-2026-08-07) | 2026-08-07 | v2.0.0 | #260–#265 (6) |
| [Round-25 audit](#round-25-audit-2026-08-06) | 2026-08-06 | v2.0.0 | #252–#259 (8) |
| [Round-24 audit](#round-24-audit-2026-08-06) | 2026-08-06 | v2.0.0 | #242–#251 (10) |
| [Round-23 audit — post-v1.9.1](#round-23-audit--post-v191-2026-08-05) | 2026-08-05 | v2.0.0 | #234–#241 (8) |
| [v1.9.0_beta2 — Full-repo audit](#v190_beta2--full-repo-audit-2026-08-01) | 2026-08-01 | v1.9.0 | #210–#233, #495 (25) |
| [v1.8.3 — Manifest run reporting](#v183--manifest-run-reporting-2026-07-27) | 2026-07-27 | v1.8.3 | #493–#494 (2) |
| [Post-v1.8.1 — Real-batch usability fixes](#post-v181--real-batch-usability-fixes-2026-07-27) | 2026-07-27 | — | #481–#492 (12) |
| [v1.8.1 — The Audit Release](#v181--the-audit-release-2026-07) | 2026-07 | v1.8.1 | #172–#209 (38) |
| [Archive: v1.0 → v1.8.1, original format](bug_tracking_archive.md) | 2026-04 – 2026-07 | v1.0 – v1.8.1 | #1–#171 |

---

## v3.0.0-beta1 — photos above some 178 megapixels (2026-12-25)

| # | Severity | Bug | Fix |
|---|---|---|---|
| 1147 | medium | Since v1.0: a 16-bit RGB picture from some 178 megapixels on was not converted by the encoder, nor by the recompressor for a resized or converted copy: cjxl refuses a PNG with an IDAT chunk of 1 GiB or more ("Getting pixel data failed", libjxl 0.11.2, 0.12.0 and 0.13.0). The file's error, exit code 1, and the source stayed | `make_png_bytes` writes what reaches that size as several IDAT chunks; below it the bytes are what they were (`tests/test_png_large_idat.py`) |

## Round-132 — a doubled XMP property, an orientation of 0 (2026-12-23)

| # | Severity | Bug | Fix |
|---|---|---|---|
| 1145 | low | A JXL whose XMP names a property twice (Canon's Digital Photo Professional writes the photo's and its thumbnail's EXIF under one name; 2 of 65 test JPEGs) gave no smaller JXL: ExifTool leaves every edit of such an XMP out, exit 0, so the new file had no marks, and the error said "does not carry its integrity record" | A property that is there twice with one value is kept once (ExifTool's `-m`, for that command of that file only). Two different values stay the file's error, which names them: Windows and ImageMagick show the first, ExifTool the last of a Rating (`_doubled_xmp_problem`, `tests/test_v300_k2_doubled_xmp.py`). The encoder and the decoder still make an error of such a TIFF or JXL |
| 1146 | low | An EXIF Orientation of 0 ("none": some phones' screenshots) was taken for damage, on tifffile's "0 is not a valid ORIENTATION": the decoder threw its own new TIFF away, and the encoder called a TIFF that has it cut short | Among the messages of tifffile that say nothing of the page (`_TIFFFILE_BENIGN`); the value is carried as it is, and any other wrong number is still refused (`tests/test_v300_k2_orientation_zero.py`) |

## Round-131 — which programs run (2026-12-23)

| # | Severity | Bug | Fix |
|---|---|---|---|
| 1140 | medium | Recompressor with libjxl 0.11: cjxl drops the orientation in a JXL's picture data, so a smaller copy of a turned photo lay on its side, exit 0 (orientations 2 to 8; resized or converted copies and libjxl 0.12 and 0.13 were right; a deleting or in-place run's pixel check caught it) | That file's error, which names libjxl 0.12 and the setup |
| 1141 | low | A copy of `cjxl.exe`, `djxl.exe`, `exiftool.exe` or `magick.exe` in the current folder or beside `python.exe` ran before the PATH's, with no word in the log | A copy chosen in the setup always runs; without a choice the log file names the PATH's copy |
| 1142 | low | v2.31.3-dev5 only: `--undated-other-scene replace` named one JXL of a TIFF of several pages and wrote over all of them; a JXL decoded to a JPEG or an 8-bit PNG with `--delete-source` was refused as another photo, though that run never deletes the JXL | Every page's JXL that shows another scene is named; only a 16-bit PNG is asked |
| 1143 | low | `jxl_photo.py setup` with a `--tools-dir` that refuses writes hung without a word, one core busy, on Python 3.12 and older (since v2.31.1; `tempfile.mkstemp` tries again without end there), and so did the wizard's settings menu when the settings file's folder refuses them. The rest is v2.31.3-dev6 only: the same for the list of programs; a list with something else where a program's name belongs ended every script in a traceback; an account whose `USERPROFILE` is empty or has no drive could run nothing; an archive that was not used left an empty tools folder | `_new_in`: one try per name, and the refusal is the error. Such a list is "cannot be used", exit 2, and the setup offers a new one; such an account has chosen nothing; the folders the setup made go again when they are empty (`tests/test_v2313_last_minors.py`) |
| 1144 | high | Recompressor with libjxl 0.11, since v2.8.0: `jxlinfo` 0.11 writes "Color space: N-byte ICC profile", read as a colour space the codec knows, so a JXL whose profile has no short form (a scanner's, one with tables) went straight through cjxl, exit 0. The TIFF or JPEG made from the new file had wrong colours: 10 to 15 dB from a lossy one, in place too, where the pixel check passed; 20 to 25 dB from a lossless one (in place the pixel check refused it). The picture in the file is whole | Both wordings are read, so a lossless master takes the careful route and its copy is right (46 dB); a lossy JXL that holds its profile whole is that file's error with a libjxl before 0.12 (`_refuse_an_old_libjxl`), as 0.12 and newer never encode it again either (`tests/test_programs_r131_distance.py`) |

## Round-130 — another photo under an existing name, and the worst part of a picture (2026-12-23)

Found by the check of the whole repository against the knowledge base
(#1131, #1135 to #1137), by round 129's check (#1126, #1127, #1133, #1134) and
by this round's plan (#1128 to #1130, #1132); all of them in published
versions but #1126 and #1127, whose cause is round 129. Regression tests:
`tests/test_crossfix_r130_minors.py`, `..._same_name.py`,
`..._same_name_others.py`, `..._worst_part.py`, `..._camera_notes.py`,
`..._unreadable_notes.py`, `..._hidden_rows.py`, `..._false_sbit.py`,
`..._colour_probe.py`. The round's check found #1138 and #1139 (#1138 was
new in v2.31.3-dev4): `..._own_products.py`.

| # | Severity | What was wrong | Fix |
|---|---|---|---|
| 1126 | low | TIFF decoder: another program (a virus scanner, an indexer) that held the new TIFF for 50 ms at the second write, the one that puts a plain maker note back (#1119), made it that file's error; held without read sharing it was called "not a TIFF, JPEG, PNG or JXL" | `_wait_while_held`: a try every 0.1 s, 2 s at most, before the first read; then one write. Held for good, or gone: the error says so |
| 1127 | low | `--restamp-moved` and `--provenance adopt` refused a JXL whose EXIF sits in a `brob` box (cjxl's own) without a maker note: "the EXIF did not come back as it was". A false alarm of #1122: ExifTool writes the same EXIF in other bytes | The box is out of the file for the write, as with a maker note, and back byte for byte |
| 1128 | **critical** | TIFF encoder: a TIFF saved under the path of one that a deleting run had archived was encoded over that photo's only copy, exit 0; with an older date it was "up to date", exit 0. The guard compares paths, and the path was the same | `_refuse_another_photo`, before the guard, whatever the flags: two different capture times are refused on a skip, and on an overwrite when the pictures show another scene (`_scene_correlation`); a JXL whose record names the JPEG or PNG of that name, or a JPEG archive, is not the TIFF's. Counted under a name of its own, exit 1 |
| 1129 | **critical** | The same in the transcoder (JPEG or PNG converted by its pixels), the recompressor and the decoder | The same rules (`_find_other_photos`, common); a copy follows its master |
| 1130 | medium | The same where one of the two files names no capture time, or neither (scans), in a run that deletes | The pictures are compared before the output is written over: another scene is refused, or written over and named with `--undated-other-scene replace` (`UNDATED_OTHER_SCENE`; the owner's choice, `tests/test_crossfix_r130_undated_choice.py`, `tests/test_wizard_undated_photos_row.py`) |
| 1131 | medium | The lossy pixel check knew the average only: a grey strip, a corner from another place or swapped channels left 32 dB and more of the whole, and `--delete-source` deleted the TIFF. It takes a fault of the memory, the codec or a driver | `_pixel_stats` gives the worst 64 x 64 tile; `_wrong_part`: 23 dB up to distance 0.1, 21 up to 0.25, none above. Never where a "no" lets a file go over another one |
| 1132 | low | Transcoder: a grainy 8-bit scan converted at distance 3 or more was "not this picture" (24.6 dB against a floor of 25 at any distance), exit 1 | 18 dB above distance 1 |
| 1133 | medium | TIFF decoder, since v2.31.1: a TIFF with a camera's maker note on page 0 and an EXIF of its own on a later page was archived and deleted, and no decode gave a TIFF: ExifTool's copy puts page 0's note into every page | After ExifTool's last write such a page loses the note again, or gets its own back with its offsets. JXLs made before decode too |
| 1134 | medium | TIFF encoder: a TIFF whose maker note ExifTool cannot read was deleted, though a decode needs `--exiftool-ignore-minor`, or gives no TIFF at all (a damaged Canon note) | The TIFF is kept, in later runs too, and the JXL carries `jxlphoto-leftout:metadata:maker-note-unreadable` |
| 1135 | low | TIFF encoder: rows of picture below the last one the header names (an uncompressed strip that is too long) were lost, and the TIFF deleted | `_hidden_rows`: a picture left out, the TIFF kept. Padding is no picture |
| 1136 | low | Transcoder: a PNG whose `sBIT` says 8 over real 16-bit samples became an 8-bit JXL at distance 0, and the PNG was deleted | The check asks whether the pixels hold more than the chunk says |
| 1137 | low | Recompressor: one failed test of a colour profile (a full temp disk) was kept as "no native form", and every later master of that profile came out labelled sRGB | "No" needs the same picture to go through without the profile; else that file's error, nothing remembered |
| 1138 | medium | Transcoder, v2.31.3-dev4 only: a JPEG or PNG the toolkit had exported beside its master was "another photo" (the JXL's record names `foto.tif`), exit 1 at every run: the same command twice was enough. The encoder said the same of a TIFF decoded beside the JXL of a JPEG | A source that carries this toolkit's own mark is no photo of its own: that rule does not speak of it |
| 1139 | medium | Transcoder: JXL to 16-bit PNG with `--delete-source`, a name used again: the PNG, by then the only copy, was written over, exit 0 | In a run that deletes the JXL its PNG is asked like every other output (#1129, #1130) |

## Round-129 — SilverFast's maker note carried as bytes, and seven neighbours (2026-12-22)

Found by round 128's check on a scan film-metadata-injector had written a
camera into (#1118, #1119), by the plan of its fix (#1120 to #1122), by round
128 itself (#1123, #1124) and by the check of the documentation (#1125); all
of them in published versions. Regression tests:
`tests/test_crossfix_r129_plain_maker_note.py`, `..._neighbours.py`,
`..._recompress_smaller.py`, `..._motion_photo.py`, `test_setup_tools.py`.

| # | Severity | What was wrong | Fix |
|---|---|---|---|
| 1118 | medium | TIFF encoder: SilverFast's maker note (`LSI1`) in a TIFF whose Make is, among others, Canon, Nikon, Minolta, Sony, Hasselblad, Sigma or Asahi: ExifTool chooses how to read a note by the Make first, read a camera's directory ("Bad format (15) for MakerNotes entry 0") and would not copy it. Past 60 KiB in the file it was left out ("Not carried", the TIFF kept), in a BigTIFF under any Make; before that it was carried with a warning | `_maker_note_plain`: a note whose format holds no offset (`LSI1`, or text from end to end) goes into the EXIF block as it is, without ExifTool. The metadata check wants the same bytes |
| 1119 | medium | TIFF decoder: the same note under such a Make failed the decode ("METADATA COPY FAILED") without `--exiftool-ignore-minor`: with it in the TIFF, ExifTool refuses every later write | `_patch_plain_notes`: the note goes into its page after ExifTool's last write, read back; ExifTool never sees it in the TIFF. This also mends a TIFF with the note on page 0 and an EXIF of its own on a later page, which could not be decoded under any Make (ExifTool copied the note into that page too); the same with a camera's note is open (known_issues.md) |
| 1120 | medium | TIFF decoder: a later page's maker note whose offsets cannot be proven to follow it is left out with a warning, as documented; since round 124 the metadata check called that loss unexpected, so the group could not be decoded at all, flag or not | What `_note_exif_left_out` names is recorded by page and reported (`if_not_carried`); the same loss on a page it did not name stays the error |
| 1121 | low | TIFF encoder: a maker note left out is found in the EXIF write, after the page's marks: its JXL had no `jxlphoto-leftout` mark (one page), or some pages had it | One more ExifTool command writes the mark, once, then the block goes last again |
| 1122 | low | `--restamp-moved` and the adopt stamp failed on a master whose maker note ExifTool cannot read ("RESTAMP FAILED"; the master untouched), and ExifTool laid the EXIF out again on every other one with a note | The Exif box of such a master is taken out for the XMP edit and put back; every master's Exif box is compared byte for byte before the replace |
| 1123 | medium | Recompressor: an 8-bit or `--none` decode, or an 8-bit export, of a master that lives in its output folder, archived where the master had been, was recompressed over it, exit 0 (mode 3, or a mode that collapses folders with a delete) | `_holds_less_why`: the marks of the two JXLs (bits, origin, profile, integrity record). Refused, exit 1, whatever the flags |
| 1124 | low | `jxl_photo.py setup`, and `setup --check`, asked `py` which Python it starts: on a PC with Python's install manager and no runtime of its own, that downloads and installs one | That one call forbids it (`PYTHON_MANAGER_AUTOMATIC_INSTALL=false`) |
| 1125 | low | Transcoder: a JPEG with more than 4,260,096 bytes after its picture (a Motion Photo with a long video) cannot be a lossless archive, a limit of the JXL format. The run ended with an error and kept the JPEG, but listed it as an environment error, so `--on-imperfect complete` did not send it; the lossy route advised `--force-transcode`; the guides said the archive keeps "a Motion Photo's video" | Not supported, from the JPEG's own bytes; the four messages and the guides say the limit |

## Round-128 — a copy never replaces its master, and photos saved during a run (2026-12-22)

Found by the review of the whole v2.31.2 set (Opus) and by the plan of its
fixes; all of them in published versions. Regression tests:
`tests/test_crossfix_r128_master_not_replaced.py`, `..._export_over_master.py`,
`..._changed_during_run.py`, `..._flush_in_place.py` (real codecs and
ExifTool, in a hostile folder; one test per state).

| # | Severity | What was wrong | Fix |
|---|---|---|---|
| 1111 | high | TIFF encoder: a reduced decode (`--depth 8`, `--none`, `--basic` or `--matrix` with another profile, a lost maker note) left beside its master was encoded over it by the next run, exit 0, in every mode where the decode lands on the original's path, `--delete-source` included: the 16-bit picture was gone. The decoder's gate knew such a TIFF is no proof (#801), the encoder did not | `_refuse_decodes_over_master`, right before the guards: the TIFF's marks and bits (`_tiff_marks`, headers), the JXL's record, and for a TIFF with neither XMP nor a profile, whose JXL holds more, the picture. Refused whatever the flags, dry run too: exit 1, both files stay. dev2 (the check's A1): a `--depth 8` decode saved again at 16 bits is judged by its mark where it names the JXL |
| 1112 | medium | JXL → TIFF: a `--none` TIFF carried nothing that said it holds less than its JXL, so no later run could tell | One mark in the XMP of its first page, `jxlphoto-reduced:none:<path id>:<content id>`, written with the pixels and read back |
| 1113 | high | Transcoder: #804's rule (an export never comes back over its JXL) held for a plain export in one place only: a resized or colour-converted export, auto mode, a deleting run in a mode that collapses folders and a renamed folder with the guard off replaced the master | `_export_over_master_why`, one rule asked by both filters |
| 1114 | medium | Transcoder: a JPEG or PNG saved again while cjxl read it was archived in its old version with a newer date, exit 0, and every later sync called it up to date | The source is compared with what the encode began to read, before the checksum lines and before the swap: the file's error, no JXL |
| 1115 | low | In-place rewrites (the recompressor's replace and group swap, the thumbnail refresh, the restamp and adopt stamp, `--repair-jbrd` and its layout repair) put the new file in the place of the only copy while it could still be in the cache only: a power cut in that second could cost it | `_flush_to_disk` before each replace; in a group, every page before the first one. A flush that fails keeps the original |
| 1116 | low | TIFF encoder: a TIFF saved again between the page analysis and its conversion, now with SubIFD images, was deleted: its identity was recorded when the conversion started. One that gained a page or layers was kept, with "a bug of the toolkit: please report it" | The identity is recorded before its pages are read; the error names the re-save |
| 1117 | low | `--restamp-moved` advised to delete by hand the JXL whose TIFF does not match it; for a TIFF decoded from that JXL, that is the master | Such a TIFF is listed apart ("the JXL is the master: keep it"); for the others: move the old JXL away, delete it once the new one is made |

## Round-setup — the setup's ExifTool download (2026-12-20)

Found while v2.31.2 was packaged for Windows. Pinned by
`tests/test_setup_tools.py::test_tested_versions_match_the_exe_and_install_md`.

| # | Bug | Script | Status |
|---|---|---|---|
| 1110 | `jxl_photo.py setup`, `[d]` for ExifTool: SourceForge no longer serves 13.59, the tested version (it keeps only the newer ones): `Could not reach ... (HTTP Error 404: Not Found): nothing was downloaded`. The download now comes from the Internet Archive's copy of exiftool.org, the same file with the same SHA-256. v2.31.1 has the old address too: install ExifTool by hand there. | jxl_photo.py | Fixed |

## Round-dev8 — the minors of round M2's check, before v2.31.2 (2026-12-20)

The last pass before v2.31.2: the seven minors of round M2's check
(`AI_tools/jxl-photo/261219_move_M2_checker_report.md`, N1–N7; N3 is the
real-photo battery's, no number) and three small items of the release
review (`AI_tools/jxl-photo/261220_v2312_release_review.md`). Pinned by
`tests/test_dev8_minors.py`, whose tests that change behaviour fail on
`becbba5`.

| # | Bug | Script | Status |
|---|---|---|---|
| 1104 | A source `--move-originals` released was deleted through its held handle with the old disposition (`FileDispositionInfo`): while another program read the photo sharing its delete (a viewer, the Explorer's thumbnails, an antivirus), its name stayed "delete pending" until that program closed it, and a run in between failed on it (`UNREADABLE`, exit 1; a moving run also `REFUSING`). The delete now asks `FileDispositionInfoEx` with POSIX semantics, through the same handle and after the same compare: the name goes when the handle closes. Where the volume has no POSIX delete the old call is made; a read-only photo is still refused. Never released (N1 of round M2's check). | jxl_photo_common.py | Fixed |
| 1105 | Elsewhere than on Windows (no hold during the last compare of a move) the copy could be rewritten in place, its date put back, while the photo was read, and the photo was deleted: the release compared only the file id, size and date. It now compares the change time too there, which every write and every date put back move. Windows unchanged (the hold refuses the write). Never released (N2 of round M2's check). | jxl_photo_common.py | Fixed |
| 1106 | The wizard: with `[D]`, the *Imperfect photos* row on complete or all and `[m]`, expert flags that send nothing (`--on-imperfect list`, or every per-class flag on `list`, typed after the row's choice) made the encoder refuse `--move-originals` (exit 2, nothing written) after the review, the summary and the time confirmation had said MOVED. Such flags are refused at the `[x]` entry and by the gates before the time confirmation; the row says the move is refused; the command line no longer carries the move; `[m]` answered while such flags are set is not kept. Never released (N4 of round M2's check). | jxl_photo.py | Fixed |
| 1107 | In a run with `--move-originals` and no `--delete-skipped`, a source kept because its JXL was up to date had two WARNINGs (the gate's and the end of the run's), and the gate's hint "`--delete-skipped` lets `--move-originals` move it" was untrue for a re-export (an older original is there) and for a photo whose class the run does not send. The gate's line is INFO when the run sends the photo's original (its one WARNING is the end of the run's), and the hint is said only where it is true. Never released (N5 of round M2's check). | jxl_tiff_encoder.py | Fixed |
| 1108 | `--move-originals` typed on a command line in modes 3, 4 or 8 (or mode 0 without an output folder) was taken, and the photo's INFO lines promised a move that never happened (no original is sent there). Refused up front now (exit 2, nothing started). Never released (N6 of round M2's check). | jxl_tiff_encoder.py | Fixed |
| 1109 | A moving run without djxl was refused (exit 1, nothing touched) with words that named `--verify-roundtrip` and the adopt scan, even with `VERIFY_ROUNDTRIP` off: it now names `--move-originals`. The docs said a photo held open "for writing" keeps the source; any program holding it open without delete sharing does. Never released (N7 of round M2's check). | jxl_tiff_encoder.py, docs | Fixed |

## Round-M2 — the minors of round M1, and the wizard asks copy or move (2026-12-19)

Round M2 of the plan of 2026-12-19 (`AI_tools/jxl-photo/261219_move_original_plan_v2.md`,
section 5) with the four minors of round M1's check
(`AI_tools/jxl-photo/261219_move_M1_checker_report.md`): the wizard's review
asks `[c]` copy / `[m]` move on its *Imperfect photos* row with `[D]` in a
TIFF job, the preset key `advanced.move_originals`, the time confirmation and
the summary say MOVED, and the docs say where a moved original lives (a
feature: no number; default copy). Pinned by `tests/test_m2_move_originals.py`,
whose tests that change behaviour fail on `60460c8`; the battery's
`complete_destination_checks` move too.

| # | Bug | Script | Status |
|---|---|---|---|
| 1100 | The last compare before `--move-originals` deletes a source took the size and date of the photo and its copy, read both whole and took them again: another program that rewrote either in place during the reads with the same size and the old date put back (to the nanosecond), or renamed a new file of that size and date over it, was not seen, and the source was deleted (a copy rewritten that way left the photo's bytes nowhere). The copy is now read first and the photo last, each through a handle held until the photo is deleted -- on Windows no other program can write to either, rename over it or delete it meanwhile, and the photo is deleted through its own handle -- and each file's id is compared with its size and date. A photo another program holds open without delete sharing, or a copy it holds open for writing, keeps the source. Never released (m1 of round M1's check). | jxl_photo_common.py | Fixed |
| 1101 | In a run that moves originals, the JXL of a photo whose source was about to be deleted was never decoded: the delete gate keeps an imperfect TIFF (layers, pages, content or metadata its JXL does not keep) before its pixel check, which it never starts for such a TIFF, while a run that copies checks every page it writes. A defective JXL would have stayed beside the moved original for good (a later run leaves that copy out). Now each page of such a photo, written by the run or skipped, is decoded and compared at the gate's thresholds before its source may move: a page the run wrote that fails is the run's error and is set aside as `<name>_jxlphoto-error.jxl` (#701); any failure keeps the source; and a photo of class D (a pixel check that failed or could not run) is never moved, so the next run tries again where the photo is. A moving run needs djxl. Never released (m2 of round M1's check). | jxl_tiff_encoder.py, jxl_photo_common.py | Fixed |
| 1102 | A temp file a kill left during the copy of an original (`<id>_<name>.tmp` beside the JXL) was removed by a later run only once it planned that photo's output; after `--move-originals` the photo is gone, so no run ever did. The encoder now also sweeps, after the same one-hour rule, the leftover temps of the originals recorded in each folder it writes into or leaves a recorded copy out of; the guide names the one case no run reaches (mode 7 with a subfolder whose export folder is empty) and says the temp can be deleted by hand. Never released (m3 of round M1's check). | jxl_tiff_encoder.py, jxl_photo_common.py | Fixed |
| 1103 | The words of a run that moves originals: the end-of-run block listed a moved photo under its class's meaning, which says "the source is kept"; `Sources DELETED` did not count moved sources and nothing next to it said where they were; and a photo's own lines said its source would not be deleted (the gate's `KEEP source`, `Not carried`, `Metadata left out`, all WARNINGs) even when it then moved, so a re-export after a move warned three or four times per run. Now a moved photo is filed under its own meaning ("its original was moved into its JXL's folder"), in the log and in the wizard's summary; the log says `Sources MOVED: N` after the originals and the `Sources DELETED` line points to it; the wizard's summary says `SOURCES MOVED` under `SOURCES DELETED` and how many of the kept then moved; and in a moving run the lines of a photo whose original it sends are INFO and say so, the WARNING of a source that stays being the send's or the release's (one per photo per run). Without `--move-originals` every line is as before. Never released (m4 of round M1's check). | jxl_tiff_encoder.py, jxl_photo_common.py, jxl_photo.py | Fixed |

## Round-M1 — move the original (2026-12-19)

Round M1 of the plan of 2026-12-19 (`AI_tools/jxl-photo/261219_move_original_plan_v2.md`),
the owner's answers: `--move-originals` (the TIFF encoder, in a run that
deletes and sends originals) deletes the source of an original once its copy
is in the JXL's folder, compared byte for byte under the record's lock and
recorded; the delete gate marks the TIFFs it keeps only for being imperfect
when it proved their JXLs; the wizard refuses the option in the expert flags
until round M2 (a feature: no number; default off). With it, minor n1 of the
round 127R minors check (a comment of `_ledger_entry` named a repair step
this plan does not have: no number). Pinned by
`tests/test_m1_move_originals.py` (the plan's table 3.1 and 3.2 as a test,
real kills, the plants on the delete path, the equivalence with a copy and a
delete by hand, round 127R's states 5 and 6 on the state the move made),
whose tests that change behaviour fail on `b244a77`.

| # | Bug | Script | Status |
|---|---|---|---|
| 1099 | The removal of an earlier copy whose photo now has a perfect JXL (R4 of round 127R) compared the copy with its source and deleted it outside the record's lock. With the move, which deletes a source while its copy is there under that lock, two runs at once that judged one photo differently could have deleted both; R4 alone never could (it deletes a copy only while its source is there with the same bytes). The compare and the delete now run under the lock; a lock held past its wait keeps the copy. Never released. | jxl_photo_common.py | Fixed |

## Round-127 — send the original when the JXL is not perfect (2026-12-18)

Round 2 of the owner's decision of 2026-12-18
(`AI_tools/jxl-photo/261218_imperfect_jxl_decision.md`, section 9): with
`--on-imperfect complete|all` (and `--on-left-out`, `--on-content-out`,
`--on-failed`), the encoder and the transcoder's JPEG/PNG → JXL send the
original of an imperfect photo into its JXL's folder, always copied (the
builds up to fix pass 4 moved it when the run deleted: #1076); every finder leaves an original sent earlier out of its
sources; a copy goes once its photo has a perfect JXL and its source is
there with the same bytes (a feature: no number; default `list`). With it,
the five minors of round 126's last check (m5 is a note outside the repo).
Pinned by `tests/test_crossfix_r127_send_original.py` (hostile folders, real
codecs, the owner's fixtures), whose tests that change behaviour fail on
v2.31.2-dev2. Then the round's check (#1047–#1054), fixed before the
version ran anywhere; those tests fail on the first build (`6743c3b`). Then
the check of that fix pass (#1055–#1060), whose tests fail on `d73c049`;
the check of fix pass 2 (#1061–#1066), whose tests fail on `dec5c50`;
the check of fix pass 3 (#1067–#1075), whose tests fail on `e59103d`;
the check of fix pass 4 (#1076–#1083), whose tests fail on `11ec30c`;
the check of fix pass 5 (#1084–#1088), whose tests fail on `7e415c2`; and,
after the check of fix pass 6, the re-plan of 2026-12-19, "a recorded copy
is never a photo" (round 127R, v2.31.2-dev4, #1089–#1094): two rules decided
from the file system alone replace the byte verdicts, pinned by
`tests/test_r127r_recorded_copy.py` (the re-plan's table as a test), whose
cells that change fail on `347b37a`; then the minors of its check
(v2.31.2-dev5, #1095–#1098), pinned by `tests/test_r127rm_minors.py`, whose
tests that change behaviour fail on `de59925`.

| # | Bug | Script | Status |
|---|---|---|---|
| 1089 | B1 of the fix-pass-6 check: a copy nobody touched stopped every job of another layout over the same tree with "Duplicate output destination" (exit 2, at every run): mode 6 with another JXL folder name, mode 2 into one folder (inside or outside the tree), mode 5, and the transcoder's mode 2 after its mode 6. A file the record of sent originals names is never a photo of a run while its photo is there (R1), in every job and layout, whatever its bytes; the decision reads no byte and no JXL mark. Never published. | jxl_photo_common.py | Fixed |
| 1090 | The re-plan's table: the same untouched copy was converted into a folder inside the JXL folder in mode 3 (and 4), at every run, and taken as a source in mode 8; and when its photo was no source of the run (its folder excluded, mode 0 over the JXL folder, the copy alone, mode 8) a run with `--overwrite` or a delete refused it ("REFUSING ... belongs to a DIFFERENT file", exit 1, at every run; an independent review). Closed by R1, which asks whether the photo is on the disk, not whether it is a source of the run. Never published. | jxl_photo_common.py | Fixed |
| 1091 | The wizard's plan compared sizes and the run read the bytes, so an edit of a copy that kept its size was counted by one of them only. Both call the same rule, decided from `stat` alone: the plan takes the run's sources in every state but one, R6's same-size file of other bytes (#1094: the plan compares sizes there, the run reads the bytes and stops). Never published. | jxl_photo_common.py | Fixed |
| 1092 | Every run read each copied original and its photo whole to decide what the copy was: once each in a plain run, the copy four times and the photo three in a `complete` run (1.4 GB per 200 MB TIFF per run, by the re-plan's count). The finders read no byte, and "already there" is decided by the record, the size and the date (2 s apart at most); any difference compares the bytes as before. The whole reads stay where they protect: a new copy's check, and before a copy is removed. Never published. | jxl_photo_common.py | Fixed |
| 1093 | m1–m3 of the fix-pass-6 check, and the words of a copy whose photo and JXL were deleted: "give it another name or move it out of the JXL folder", followed into another folder of the tree, made every later run fail; "another version ... keep the one you want" invited the delete of the only copy of a version; a file put at a copy's name was called "the copy ... changed since", and the guide said any other file there stopped the run; "made from another version" was said of a JXL made from the copy itself. The words say only what `stat` shows (the size or date differ from the record; the photo there or not) and one advice, "give it another name"; the guide's "The next runs" is rewritten around the two rules. Never published. | jxl_photo_common.py, docs | Fixed |
| 1094 | A record of sent originals deleted by hand, or a restore that does not bring it back, made every run of the layout that sent stop with "Duplicate output destination" (exit 2). A file no record names, in the folder of its own JXL, byte for byte the same as the one other source of that JXL, is left out (R6, the design's own rule, as a fallback); every other shape stops as before. The only change for a run that does not send: such a file put there by hand. Never published. | jxl_photo_common.py | Fixed |
| 1095 | m2 of the round 127R check: a one-file run or a `--serve` job on a file the record of sent originals names (photo-backup gives jxl-photo a file of the library, where a `complete` run had copied originals into the JXL folder) ended with exit 0, nothing written and nothing said (an INFO line at most; the serve answer `"not_perfect": []`): photo-backup counted "CONVERT FAILED ... jxl-photo wrote no JXL (JP-3)" and copied the file as it is, where v2.31.2-dev3 converted it. The rule is unchanged (the file is left out of the run); the run now says so where a caller reads it: a WARNING ("it is the one file this run was given: no output is written for it, on purpose (not a failure)") and an entry in the run's list, `--summary-json` and the serve answer's `not_perfect` (class `safety_gate`, action `left out of the run`; an untouched copy names no output, so no folder's list file keeps a line for it). Never published. | jxl_photo_common.py, jxl_tiff_encoder.py, jxl_jpeg_transcoder.py | Fixed |
| 1096 | m3 of the round 127R check: `--run-preset` exited 1 for a preset it refused before anything was started (options that cannot run together, as `on_imperfect: complete` with the overwrite guard off; a preset that deletes or replaces in place; its folder or manifest gone; a corrupt preset; a manifest refused before its first row): the code of a run that finished with errors, so a batch file said "finished with errors" for a run that never started. Exit 2 now, as a script refusing its command line; a run that started keeps 0 or 1, a script's own exit 2 included (it may come after work). The deleting preset's refusal and its exit 1 were published and documented (`automation.md`); the docs say 2. | jxl_photo.py, docs | Fixed |
| 1097 | m1 and m6 of the round 127R check: the WARNING for a recorded copy whose photo is there said the photo "is the photo the run converts" also when the run did not take it (its folder excluded, mode 0 over the JXL folder, the copy given alone); the INFO of an untouched copy said "the size and date of the record", and the record holds no date (the photo's date is compared). Words only. Never published. | jxl_photo_common.py | Fixed |
| 1098 | m4 and m5 of the round 127R check: the guide of the complete destination and `upgrading.md` did not say what a decision by size and date cannot see: an edit of a copy that keeps both is taken for an untouched copy (INFO, not listed); a same-size version of the photo saved within 2 s of the copy's date is `ORIGINAL ALREADY THERE`; a library copied without its dates makes every untouched copy WARN, and a `complete` run read it and its photo whole, at every run. Nothing is sent, converted or deleted differently in any of them; both pages now say so, and how to end the third. Never published. | docs | Fixed |
| 1084 | B1 of the fix-pass-5 check: the WARNING for a copy edited after its photo was deleted said "move this file out of the JXL folder and convert it from there"; moved back to the photo's own path, the next plain run converted it over the JXL that held the only copy of another version of the photo. It now says to give the file another name (or convert it from a folder whose JXL is not that one) and never to put it back at the photo's path while that JXL holds another version; the guide and `upgrading.md` say the same. Never published. | jxl_photo_common.py, docs | Fixed |
| 1085 | B2 of the fix-pass-5 check: a copy edited where it is while its photo is there (a viewer's rotate, keywords written into it) was a photo of the run, and every run of the tree stopped with "Duplicate output destination" (exit 2), modes 2, 5, 6, 7 and the transcoder. It is left out with a WARNING (the copy of X, changed since; X is still there and is what the run converts; give it another name or move it out of the JXL folder), never converted, overwritten nor removed; the photo converts as usual. The wizard's plan sees a change of size only. Never published. | jxl_photo_common.py | Fixed |
| 1086 | m1 of the fix-pass-5 check: an older original was "move or delete it when it is no longer wanted"; after a restore that gave an earlier version today's date it is the only copy of its version. It is never overwritten nor removed, may be the only copy of that version: check it before you delete it. Never published. | jxl_photo_common.py | Fixed |
| 1087 | m2 of the fix-pass-5 check: the decoder with `--overwrite` (with or without `--no-overwrite-guard`), and the transcoder's decode with `--overwrite --force-convert` or on one file, wrote over an original the encoder had copied beside its JXL; once its photo is gone that copy may be the only one of its version. Neither ever writes over a file the folder's record of sent originals names, and the run says so; a file no record names is judged as before. Never published. | jxl_tiff_decoder.py, jxl_jpeg_transcoder.py | Fixed |
| 1088 | m3 of the fix-pass-5 check: a deleting run without `--delete-skipped` kept every up-to-date photo with a safety-rule entry, which blocked the copy of its original ("ORIGINAL NOT SENT" at every run, also for an original already there; an archive made with `list` was never completed) and said "not all pages succeeded" for a layered TIFF. The copy is looked at first ("already there"); a photo kept only because the run does not delete up-to-date sources gets no safety-rule entry when its JXL leaves something out, so its original is copied; its KEEP line says `up to date`. What the gate deletes does not change. Never published. | jxl_photo_common.py, jxl_tiff_encoder.py | Fixed |
| 1076 | After the fix-pass-4 check, the owner's decision of 2026-12-19: almost every failure the checks found came from the state a MOVE leaves (the JXL folder holding the only copy of a photo). This version only copies: a deleting run copies the original of an imperfect photo like a run that deletes nothing, and the source stays (the delete gate never deletes the source of an imperfect JXL); a "moved" line the fix-pass builds wrote in the record is read as "nothing was sent here". A move gets a round of its own. Never published. | jxl_photo_common.py, jxl_photo.py, jxl_tiff_encoder.py, jxl_jpeg_transcoder.py | Fixed |
| 1077 | B1 of the fix-pass-4 check: the record skipped every line starting with `#`, and the file name is its first column: a photo named `#7 [1] 50%.tif` was never recorded, and every later run in modes 2, 5 and 6 stopped with "Duplicate output destination" (exit 2). A name holding U+0085, U+2028 or U+2029 was cut in two by `splitlines()` the same way. Only the header and the exact column line are skipped, and the file is split on `\n` alone. Never published. | jxl_photo_common.py | Fixed |
| 1078 | m4 of the fix-pass-4 check: after a tree was moved (or reached through a junction or a `subst` drive), an older copy whose photo was gone was refused by every deleting run (exit 1, also with `--provenance content`): its JXL names the photo's place of before. The record keeps the photo's place as its JXL writes it, and the JXL is compared with that too. Never published. | jxl_photo_common.py | Fixed |
| 1079 | m2 of the fix-pass-4 check: the record's line was written before the copy took its name, outside the lock; another run's write in between pruned the line of a file not there yet (2 of 2000 moves lost their line). The lock is held from the line to the final name. Never published. | jxl_photo_common.py | Fixed |
| 1080 | m3 of the fix-pass-4 check: anything at the lock's name that cannot be opened (a folder, a read-only file) or a folder where files cannot be created made each send wait 30 s, then 30 s more, and say "held by another run". Only the brief access error of a lock another run is deleting is waited for; anything else fails within a second with the real reason, and nothing waits a second time. Never published. | jxl_photo_common.py | Fixed |
| 1081 | m5 of the fix-pass-4 check: the transcoder's sampling rule was a ratio, and a grey JPEG always passed; libjxl takes a frame only when every factor is 1 or 2. 4x1/2x1/2x1, 3x1 everywhere and a grey 4x1, 3x3 or 4x4 were "environment: run again", never sent; now "not supported". Never published. | jxl_jpeg_transcoder.py | Fixed |
| 1082 | B2 of the fix-pass-4 check, as copy only leaves it: the user deletes a photo and edits its copy in the JXL folder; every later run ended in exit 1 with a hint (`--provenance content`, `--restamp-moved`) that does not help. The copy is left out with a WARNING that says what it is, which bytes its JXL was made from and what to do; it is never converted over that JXL, with `--overwrite` or `--no-overwrite-guard` too (in the owner's case the JXL is the only copy of a newer version). Never published. | jxl_photo_common.py | Fixed |
| 1083 | m7 of the fix-pass-4 check: `upgrading.md` still described the round before its record (a copy you made left out, a copy of other bytes stopping the run). It describes the copy, the record and its lock, and the WARNINGs of later runs. Never published. | docs/upgrading.md | Fixed |
| 1067 | B1 of the fix-pass-3 check: an older original's "superseded" mark was written at the very end of the run; a deleting run killed after its gate had deleted the new version never wrote it, and every later deleting run refused the old copy (exit 1) while `--sync` called it up to date. The record keeps no verdict any more: every run decides from the line and the files as they are (its photo there with other bytes: older; gone, with a JXL of that photo at its place: left out with a WARNING; gone with no JXL: a photo of the run). The same rule closes a case the check did not name: an original a deleting run MOVED beside its JXL was refused by every later deleting run (its JXL names the old place: exit 1); it is left out with a WARNING now. Never published. | jxl_photo_common.py | Fixed |
| 1068 | B2 of the fix-pass-3 check: the transcoder read a JPEG's frame header in its first MiB only, so a CMYK JPEG with its print profile (1.8 or 2.7 MB of APP2), an arithmetic JPEG behind a large XMP and a 4:1:1 JPEG were "environment: run again", never sent. The markers are walked to the frame header segment by segment, bounded by the file; a chroma sampling libjxl cannot rebuild (a factor not 1 or 2 times the largest) is "not supported" too. Never published. | jxl_jpeg_transcoder.py | Fixed |
| 1069 | B3 of the fix-pass-3 check: the "superseded" mark was never taken back: a photo given the copy's bytes again was deleted next to it by a deleting run, and from then on the only copy was left out of every run as "an older original ... move or delete it". Gone with #1067: the copy is the copy again while the photo has its bytes, and once the photo is gone it is never called older nor "delete it". Never published. | jxl_photo_common.py | Fixed |
| 1070 | m1 of the fix-pass-3 check: an older original was never in its folder's `jxlphoto_not_perfect.txt` (its entry had no output). It carries its photo's output now. Never published. | jxl_photo_common.py | Fixed |
| 1071 | m2 of the fix-pass-3 check: the wizard's plan left out a recorded file of the recorded size also when it was recorded from another photo, and missed the collision the run then stops on. The plan needs the photo the record names, as the run does; a same-size replacement of a copy is still seen by the run only. Never published. | jxl_photo_common.py | Fixed |
| 1072 | m3 of the fix-pass-3 check: the record kept the photo's absolute path, so a tree moved or copied elsewhere stopped with "Duplicate output destination" once the photo was saved again. The photo is recorded relative to the record's folder (absolute only across drives). Never published. | jxl_photo_common.py | Fixed |
| 1073 | m4 of the fix-pass-3 check: a file of another program named `jxlphoto_sent_originals.txt` was written over or removed. It is left as it is, and nothing is sent into its folder. Never published. | jxl_photo_common.py | Fixed |
| 1074 | m5 of the fix-pass-3 check: two runs at once into one folder could lose a line of the record (a thread lock only), or refuse a send. A lock file beside it, held by an open handle (a killed run's is free), serializes them across processes. Never published. | jxl_photo_common.py | Fixed |
| 1075 | m6 of the fix-pass-3 check: "older" was decided by "other bytes" only, so a moved newer version was called "an older original ... move or delete it" after an earlier one was put back. "An older original" only while the photo's file is newer, else "another version". Never published. | jxl_photo_common.py | Fixed |
| 1061 | B1 of the fix-pass-2 check: option 2 left out ANY unmarked file of other bytes at a place where an original would be sent, also where nothing was ever sent (modes 3/4, a `list` run, mode 2 into the input root): a real photo of that name was skipped and, after a deleting run, called up to date; and in the owner's own case every later deleting run refused the old copy (exit 1). Every send is now recorded in `jxlphoto_sent_originals.txt` (name, size, MD5, how, the photo it came from; written before the file takes its name); only a recorded file, still the bytes recorded, is left out (the same bytes as its photo: the copy; other bytes and sent from that photo: an older original, listed H and marked superseded so it stays out after its photo is gone). Anything else behaves as v2.31.2-dev2. Never published. | jxl_photo_common.py | Fixed |
| 1062 | B2 of the fix-pass-2 check: fix pass 2 made the transcoder's CMYK and arithmetic-coded JPEGs (cjxl cannot read them) and its `METADATA PARTIAL` errors "environment: run again", never sent. A sound JPEG cjxl fails on is read for its header (`_jpeg_unsupported_kind`: SOF9-11/13-15, four components, Adobe transform 2) and is F; `METADATA PARTIAL` is raised as C. Never published. | jxl_jpeg_transcoder.py | Fixed |
| 1063 | B3 of the fix-pass-2 check: the encoder's metadata gate read "unexpected" from a reason that quotes the photo's name ("an unexpected visitor.tif": A became C and was moved). The gate's reason carries the verdict's class (`_ClassedText`). Since v2.31.2-dev2 (the list's class only). | jxl_tiff_encoder.py | Fixed |
| 1064 | m1 of the fix-pass-2 check: a source this account cannot read (an ACL, a share, EFS) was "damaged" (E) and a deleting run that sends moved it. A read error is `READ_ERROR_PREFIX`, the environment (G), never sent. Never published. | jxl_photo_common.py, jxl_tiff_encoder.py, jxl_jpeg_transcoder.py | Fixed |
| 1065 | m2/m3 of the fix-pass-2 check: the wizard's plan left out any file at a sent place (a decode the toolkit wrote too), so it missed the collision the run then stops on; mode 7 listed an older original as "another file". Both read the ledger now. Never published. | jxl_photo_common.py | Fixed |
| 1066 | m4 of the fix-pass-2 check: the guide's paragraph on older originals was glued to the one before it and said "each run". Docs only. | docs | Fixed |
| 1055 | B1 of the fix-pass check: a class word in the photo's OWN name ("damaged", "truncated", "corrupt", "unsupported", "PSNR") still made a safety refusal (H) or an environment failure (G) read as a class that sends, through names built from it (a page output `damaged_page1.jxl`, a staged name, a temp), and a deleting run moved the TIFF. A class that sends now comes only from where the finding is made (`_NPFailure`, `_note_failure_class`, the encoder's unsupported/damaged/pixel/tag-box errors, the transcoder's damage, lossless and content checks, the refusals and the staging moves noted H or G where they are decided); words give only G or H, and a KEEP line's words never add a class that sends. The decoder's and the recompressor's errors not classed where they are raised are listed G or H (they never send). Never published. | jxl_photo_common.py, jxl_tiff_encoder.py, jxl_jpeg_transcoder.py, jxl_recompressor.py | Fixed |
| 1056 | B2 of the fix-pass check: `_same_file` answered "two files" when one spelling had no file id (0), and the "already there" move deleted the source next to itself. A missing file id or volume is "cannot tell": nothing sent, removed or deleted. Never published. | jxl_photo_common.py | Fixed |
| 1057 | m1 of the fix-pass check: a single-file run sent its original in modes 3 and 4, and a later folder run converted it into a nested folder. A single-file run follows the rule of a run over its folder in the same mode. Never published. | jxl_photo_common.py | Fixed |
| 1058 | m2 of the fix-pass check: the wizard refused, before the HHMM, typed flags that send nothing (`--on-imperfect complete --on-content-out list --on-failed list` with the guard off). Refused only when a class is really sent. Never published. | jxl_photo.py | Fixed |
| 1059 | m3 of the fix-pass check: the guide and the version history claimed what the code did not do yet (words, no file id, modes 3/4 for a single file). True now. Docs only. | docs | Fixed |
| 1060 | m1 of round 127's first check, the owner's option 2: a photo saved again after its original was sent stopped every run of modes 2, 5, 6 and 7 ("Duplicate output destination", exit 2). The older original at that place (another content, no `jxlphoto-src` mark) is left out of the run with a WARNING naming both files, never overwritten nor removed; the photo is listed "not sent: an older original is already there" and the new version is converted. Never published. | jxl_photo_common.py | Fixed |
| 1047 | B1 of round 127's check: with an output folder that is the input folder under another name (a junction; also a symlink, a `subst` drive, a share of a local folder), a run that sends deleted its sources even without `--delete-source` ("the copy that leaves" removed the source itself), and a deleting run deleted a CMYK TIFF that has no JXL ("already there", then the move's delete). The sent place and the source are compared by file identity (`_same_file`: volume and file id) before anything is taken for a copy, removed or deleted; one file, or no way to tell, = nothing sent, removed or deleted. Never published: the first build of v2.31.2-dev3 only. | jxl_photo_common.py | Fixed |
| 1048 | B2 of round 127's check: with `--staging`, the original went into the staging folder (an entry kept the staged write path), and a deleting run moved it there (to another volume too). The planned final output decides the place; an entry naming a staged path takes the final one, which also puts `jxlphoto_not_perfect.txt` in the JXL's folder (that part since v2.31.2-dev2). Never published. | jxl_photo_common.py | Fixed |
| 1049 | B3 of round 127's check: the class of an error or a KEEP line was read from the whole reason, paths included: a folder named `Damaged negatives` turned the overwrite guard's refusal (H, never sent) into "damaged" (E, sent), and a deleting run moved the TIFF. The class is read from the reason without the source's and the output's paths, their folders and names (`_np_reason_words`). The list's misreading since v2.31.2-dev2. | jxl_photo_common.py | Fixed |
| 1050 | m2 of round 127's check: the wizard's review row said "listed" in place and in modes 3/4, while the job still passed `--on-imperfect` (a per-page check turned on, "not sent" per photo). The option is passed only where the row offers it (`_imperfect_can_send`). Never published. | jxl_photo.py | Fixed |
| 1051 | m3 of round 127's check: a per-class `send` (or `--on-imperfect complete/all`) typed in the expert flags with the overwrite guard off or the Output profile reached the script, which exits 2 after the HHMM. Refused before it. Never published. | jxl_photo.py | Fixed |
| 1052 | m4 of round 127's check: a temp a killed send left was swept only by a run that plans that output again, never when the moved original had left the input. A send sweeps the stale temps of its own place, and the guide says when one is left for the user. Never published. | jxl_photo_common.py, docs | Fixed |
| 1053 | m5 of round 127's check: a deleting run deleted the source next to a same-bytes file already at the place without flushing that file to the disk (the gates do, #617). Flushed first; a file that cannot be flushed keeps the source. Never published. | jxl_photo_common.py | Fixed |
| 1054 | m6 of round 127's check: a transcoder decode with `--on-imperfect` said "the original is COPIED ..." (nothing is sent there); a single file in mode 2 was "not sent ... (use mode 2, ...)". A decode says nothing, a single-file run sends to its JXL's folder. The unused `_drop_sent_original_pairs` is gone. Never published. | jxl_jpeg_transcoder.py, jxl_photo_common.py | Fixed |
| 1043 | m1 of round 126's last check: the encoder's dry run listed "picture content left out: the output is written" next to "not converted" for a TIFF it would refuse by its header (a CMYK TIFF with layers). An entry of a class that writes nothing ("not converted") drops the source's A/B entries, like a failure. Never published. | jxl_photo_common.py | Fixed |
| 1044 | m2 of round 126's last check: the reader of `jxlphoto-leftout:` said "no marks" for a JXL whose box runs past the end of the file, and nothing for a file of zero bytes, a file that is not a JXL or a read error. Each is "cannot read": the up-to-date output is listed `not_verified`; a bare codestream has no box and no mark. v2.31.2-dev2 only. | jxl_photo_common.py | Fixed |
| 1045 | m3 of round 126's last check: the class `not_verified` said "nobody compared its pixels" on screen while it lists an up-to-date JXL whose marks could not be read, and the reason held Python's error text. Its words now say what it lists ("check the JXL"), and the reason is plain. v2.31.2-dev2 only. | jxl_photo_common.py | Fixed |
| 1046 | m4 of round 126's last check: `upgrading.md` said no old count changed in v2.31.2-dev2, but a `--sync --delete-source --delete-skipped` run over a master marked `jxlphoto-leftout:metadata:exif-...` no longer counts it in `metadata_unexpected` (the truer count; the TIFF is kept either way) and says `Not carried` for it. Said now. Docs only. | docs/upgrading.md | Fixed |

## Round-126 — the list of every photo that did not become a perfect JXL (2026-12-18)

Round 1 of the owner's decision of 2026-12-18
(`AI_tools/jxl-photo/261218_imperfect_jxl_decision.md`, section 9): every
source that did not become a perfect output is named, with a class, its
reason, its output and what was done, at the end of the run, in
`--summary-json` and a serve answer (`not_perfect`), in the wizard's summary,
in `jxlphoto_not_perfect.txt` of the destination folder, and, when its JXL is
written, as `jxlphoto-leftout:` in the JXL (a feature: no number). With it,
the bugs below; then the distance floor only for the libjxl versions measured
(the owner's call) and the three minors of round 125's fix-pass check.
Nothing deletes more than before; exit codes do not change. Then the six findings of its check (#1029–#1034) and the eight of the check of
that fix pass (#1035–#1042), fixed before the version ran anywhere. Pinned by
`tests/test_crossfix_r126_not_perfect.py` (hostile folders, real codecs and
the owner's fixtures), whose tests that change behaviour fail on
v2.31.2-dev1.

| # | Bug | Script | Status |
|---|---|---|---|
| 1022 | N-15 of the whole-series review: the transcoder compared a lossy JXL's pixels with its JPEG or PNG only inside its delete gate, so a run without `--delete-source` wrote a JXL below the PSNR floor (20 dB at `--distance 15`, measured) with `OK`. The comparison now runs in every run, right after the metadata check and before the JXL takes its final name; a picture that cannot be compared (a lossy ICC profile, a CMYK JPEG) is a warning, `Pixels not compared`, never an error, and the delete gate reuses the verdict. Present since the check exists (v2.31.1). | jxl_jpeg_transcoder.py | Fixed |
| 1023 | The transcoder left a JXL that failed its pixel check under its final name (the encoder renames it, #701): the next `--sync` took it as up to date and never tried again. It is set aside as `<name>_jxlphoto-error.jxl` (`_set_failed_output_aside`, now common), the file's error, and the next run converts the source again. v2.31.1 only. | jxl_jpeg_transcoder.py, jxl_photo_common.py | Fixed |
| 1024 | What a conversion left out was said only by the run that wrote the JXL: a later `--sync` run read `SKIP (up to date)` and `metadata_left_out: 0` for the same JXL (measured on the transcoder). The JXL now carries `jxlphoto-leftout:` for what it does not hold, and an up-to-date JXL with the mark is on the run's list again. Every released version. | jxl_tiff_encoder.py, jxl_jpeg_transcoder.py | Fixed |
| 1025 | Round 125 took every libjxl from 0.12 on as encoding a lossy distance below 0.05 as 0.05, so a future cjxl that really encodes below it would get a record saying `d=0.05`. The floor is now known only for the versions measured (0.11: 0.01; 0.12 and 0.13: 0.05, measured again on the three builds); any other version is "not tested": the record keeps the distance asked, every judgement that can delete a TIFF takes the cautious 0.05, and the clamp warning says the floor was not tested. v2.31.2-dev1 only. | jxl_photo_common.py, jxl_tiff_encoder.py, jxl_recompressor.py, jxl_jpeg_transcoder.py | Fixed |
| 1026 | m1 of round 125's fix-pass check: with `MASTER_MAX_DISTANCE` below the floor, every KEEP line, the start warning, the summary and the wizard's note advised "or raise MASTER_MAX_DISTANCE to 0.05, to delete it", which deletes nothing for a JXL encoded above the floor (at `--distance 1`) or with no record. The advice is now the one that works for that file: raise the limit AND encode at the floor, or `--distance 0` only for a record that cannot be read. Fail-safe (one wasted run). v2.31.2-dev1 only. | jxl_tiff_encoder.py, jxl_photo.py | Fixed |
| 1027 | m2 of round 125's fix-pass check: a record written while cjxl's version could not be read said the distance asked (`d=0.01`) for what may be a 0.05 encode, and a later run with cjxl 0.11 under a 0.03 limit deleted that TIFF but kept the identical encode recorded with its version known. The version is now also read from the banner cjxl prints at every encode, and a recorded distance is judged at the floor of the libjxl its History entry names (the cautious 0.05 when it names none or an untested one), never below the installed cjxl's. Every version that writes the record (not a regression of round 125). | jxl_photo_common.py, jxl_tiff_encoder.py | Fixed |
| 1028 | m3 of round 125's fix-pass check: with the cjxl's version unknown, the KEEP text said "which this cjxl encodes as 0.05" and "encoded at distance 0.05" as facts. It now says "judged as 0.05" and why (the version could not be read, or its floor was not tested); the wizard's note the same. v2.31.2-dev1 only. | jxl_tiff_encoder.py, jxl_photo.py | Fixed |
| 1029 | B1 of round 126's check: a dry run did not give the list: the transcoder listed nothing (what a pixel encode cannot carry was recorded only after the write), the recompressor not its policy skips (recorded after the dry run returned). A dry run now records what the real run decides before it writes (`_dry_run_list`: what the source holds that the JXL cannot carry, an up-to-date output's marks, the refusals; the recompressor's policy skips and unreadable marks; the decoder's refusals of an original master or an edited TIFF). Never published: the first build of v2.31.2-dev2 only. | jxl_jpeg_transcoder.py, jxl_recompressor.py, jxl_tiff_decoder.py | Fixed |
| 1030 | B2 of round 126's check: the encoder wrote `jxlphoto-leftout:` but never read it: what only the encode finds (EXIF tags the block cannot hold) dropped off the list on the next up-to-date run. The planning reads the marks of every output it will skip (`_note_skipped_leftout`, in Python), a dry run's too. Never published. | jxl_tiff_encoder.py | Fixed |
| 1031 | m1 of round 126's check: a TIFF with Photoshop layers was listed twice, once as "only metadata left out" (the metadata check's reported tag 37724). A reported difference of tag 37724 is picture (`_NP_PICTURE_KEYS`): one entry. Never published. | jxl_photo_common.py | Fixed |
| 1032 | m2 of round 126's check: the reader of the mark (`_xmp_leftout_marks`) looped for ever on a `brob` box of size 0 (the last box, to the end of the file), on every up-to-date skip of the transcoder. It ends there now, and an `xml ` box of size 0 is read to the end. Never published. | jxl_photo_common.py | Fixed |
| 1033 | m3 of round 126's check: with a staging folder, a JXL that failed the transcoder's pixel check was deleted (its folder not made yet, or another volume) instead of renamed `_jxlphoto-error.jxl`. The folder is made and another volume is a copy through a temp beside the target. Never published. | jxl_photo_common.py | Fixed |
| 1034 | m4 of round 126's check: a source whose conversion failed or was refused kept a planning entry saying "the output is written" (class A or B). Such entries are dropped at the end of the run; an up-to-date output's marks stay. Never published. | jxl_photo_common.py | Fixed |
| 1035 | B1 of the fix-pass check: the encoder's dry run did not list what convert_one decides from the TIFF before it writes: a page refused by its header (CMYK, palette, MINISWHITE, Lab/YCbCr, planar-separate, a channel count, float, a depth) and the EXIF tags the master's block cannot hold. The header checks are one function (`_page_unsupported`) used by convert_one and by the dry run (`_dry_run_encoder_list`, which also reads the page's EXIF as convert_one does). Never published. | jxl_tiff_encoder.py | Fixed |
| 1036 | m2 of the fix-pass check: one up-to-date master with a damaged box header (a 64-bit size cut short or past 2**63) made the encoder's whole `--sync` run end in a traceback: the mark reader let `struct.error`/`ValueError` out. Any failure of the reader is "cannot tell" (`_read_leftout_marks`) and the output is listed `not_verified`; the run goes on. Never published. | jxl_photo_common.py, jxl_tiff_encoder.py, jxl_jpeg_transcoder.py | Fixed |
| 1037 | m3 of the fix-pass check: a kill during the cross-volume copy of an error JXL left `<uuid>_<stem>_jxlphoto-error.jxl.tmp` that no sweep took. The temp is named as the final output's (`<uuid>_<name>.jxl.tmp`), which the next run's orphan sweep removes once stale. Never published. | jxl_photo_common.py | Fixed |
| 1038 | m4 of the fix-pass check: the encoder read an up-to-date output's marks before its overwrite guard, so an output another TIFF of the same name made (refused) put its mark under this TIFF. Read after the guard. Never published. | jxl_tiff_encoder.py | Fixed |
| 1039 | m1 of the fix-pass check: the recompressor's dry run with the default "ask" policies and no one to ask listed nothing, while the real run skips them (and lists them). A dry run with no terminal makes the same skips; with one, it lists them "(the run would ask)". Never published. | jxl_recompressor.py | Fixed |
| 1040 | m5 of the fix-pass check: a TIFF a policy writes nothing for (`--multipage-mode skip`) kept a planning entry saying "the output is written". Dropped as for a failure. Never published. | jxl_photo_common.py | Fixed |
| 1041 | m6 of the fix-pass check: a master whose encode left out an EXIF tag, in a `--delete-skipped` run, was listed twice, once as an unexpected metadata difference. Its mark's tags are the TIFF's "not carried" keys, as in the run that wrote it (the TIFF is kept for them, as before). Never published. | jxl_tiff_encoder.py | Fixed |
| 1042 | m7 of the fix-pass check: the transcoder's dry run put its refusals in the old `failures` key (empty in a dry run before) and ended with `Errors (N):`. They are `safety_gate` entries of the list only. Never published. | jxl_jpeg_transcoder.py | Fixed |

## Round-125 — the review of rounds 113–124 (2026-12-18)

The fixes of a review of rounds 113–124 read as one change
(`AI_tools/jxl-photo/261217_whole_series_review.md`: its blocker B1 with S2,
its minors m2–m4; m1 was AGENTS.md only) and two notes of the owner
(2026-12-14: the distance record, the derivative advice); then the two
findings of its check (#1020, #1021), fixed before the version ran
anywhere. Pinned by `tests/test_crossfix_r125_review_fixes.py` (hostile
folders, real codecs), whose tests that change behaviour fail on v2.31.1,
and those of the fix pass on its first build.

| # | Bug | Script | Status |
|---|---|---|---|
| 1014 | B1 of the review (the owner's call: refuse): `--strip --delete-source` deleted a TIFF whose JXL held none of its EXIF, XMP, IPTC or GPS (the metadata check does not run under `--strip`, and its gate answered "nothing to keep"; the tag box gate alone kept a TIFF with a large Photoshop block). The encoder now refuses `--strip` or `STRIP_METADATA = True` with `--delete-source` or `DELETE_SOURCE = True` (exit 2, before any file), as the decoder refuses `--none --delete-source`; the wizard's "Strip metadata" conflicts with Delete originals (also the script's own `STRIP_METADATA`); the gate keeps a TIFF under strip, an existing master included (S2). Present in every released version that had `--strip` and `--delete-source`. | jxl_tiff_encoder.py, jxl_photo.py | Fixed |
| 1015 | m2 of the review: a TIFF holding two things the encoder does not carry (Photoshop layers and DNG private data, layers and a private tag over the tag box's limit, two pages each with its own) was an ERROR with no JXL: `_note_unarchivable_content` named its first finding only, and the metadata check took the second loss for an unexpected one. Every finding of every page is recorded and named in the `Not carried` line; the TIFF converts and is kept, as in v2.31.0. v2.31.1 only. | jxl_tiff_encoder.py | Fixed |
| 1016 | m3 of the review: the recompressor's in-place swap of a multi-page document read each page's integrity record again before the swap, but not its tag box against the source's nor the box's mark, which the swap of one file reads. A box changed between the page's write and the group's swap (the longest window: the group waits for every page) could replace the only copy. It reads both now. v2.31.1 only. | jxl_recompressor.py | Fixed |
| 1017 | m4 of the review: `Metadata left out` said "over the tag box's limit" for Photoshop layers, DNG private data or Photoshop resources, which are not carried for reasons of their own. Each has its reason now (`_REPORTED`, an exact rule per tag). v2.31.1 only. | jxl_photo_common.py | Fixed |
| 1018 | The owner's note of 2026-12-14: with libjxl 0.12 or newer, `--distance 0.01` encodes exactly as 0.05 (the run said so), but the encode record said `cjxl d=0.01`. The encoder, the recompressor and the JPEG transcoder now record the distance cjxl really encodes at (`_effective_distance`: below the installed cjxl's floor, the floor; 0 and every distance at or above it as given; an older entry is never rewritten), and `MASTER_MAX_DISTANCE` compares a page this run writes by the same distance. Present since the record exists with libjxl 0.12 ([known issues](../known_issues.md)). | jxl_photo_common.py, jxl_tiff_encoder.py, jxl_recompressor.py, jxl_jpeg_transcoder.py | Fixed |
| 1019 | The owner's note of 2026-12-14: a derivative of a JPEG archive (jbrd box) under the default policy got NO derivative, and the warning advised `--on-downgrade` / `--on-regeneration` / `--on-unknown`; what writes it is `--jbrd-policy convert`. The warning now groups the files by the options that write them, each with its reason; the wizard ends a run that wrote nothing and skipped every file with a line that says so, not "Conversion completed successfully!". | jxl_recompressor.py, jxl_photo.py | Fixed |
| 1020 | B1 of round 125's check: with #1018, `MASTER_MAX_DISTANCE` judged a page this run writes by the distance cjxl encodes it at, but an existing master by the distance its record NAMES: with libjxl 0.12 or newer and a limit below 0.05, a master v2.31.1 wrote at `--distance 0.01` (record `d=0.01`) let `--delete-skipped` delete its TIFF while the master of the same encode written now (`d=0.05`) kept it, and the KEEP lines advised "encode at distance 0.03 or lower" to a run that was at 0.01. A recorded distance now goes through the same floor (`_judged_distance`: the installed cjxl's, 0.05 when its version is unknown), so both get one answer, and when the limit is below the floor the start warning, the KEEP lines, the summary and the wizard's note say that only `--distance 0` meets it, or to raise the limit to the floor. Never published: the first build of v2.31.2-dev1 only. | jxl_photo_common.py, jxl_tiff_encoder.py, jxl_photo.py | Fixed |
| 1021 | m1 of round 125's check: with #1018, a cjxl whose version probe failed (a timeout under load) was taken as libjxl 0.12 or newer for the record too, so a libjxl 0.11 run at 0.01-0.04 recorded `d=0.05` for a real 0.01-0.04 encode. An unknown version now records the distance asked (`_effective_distance`, `_known_distance_floor`); the judgements keep the cautious 0.05 (a TIFF is never deleted on a guess), and the clamp warnings say the version could not be read. Never published: the first build of v2.31.2-dev1 only. | jxl_photo_common.py, jxl_tiff_encoder.py, jxl_recompressor.py, jxl_jpeg_transcoder.py | Fixed |

## Round-124 — the metadata check decides (2026-12-09)

Round 124 of the cross-review fixes (plan
`AI_tools/jxl-photo/261207_Fable_plan_crossreview-fixes.md`, section 3.3, the
owner's decisions D-5, D-11 and D-12; round 119's M-3, round 120's N-10,
round 121's N-3, dev23's R-1 and R-2). The metadata check of round 117 is
enforced on every route (`_METADATA_ENFORCE`): a difference the route makes
on purpose (`_MAY_CHANGE`) passes, one it cannot carry (`_REPORTED`, common)
is a WARNING per file (`Metadata left out`) and keeps the source at every
delete gate and in-place swap (`_metadata_keep_reason`, `_metadata_judge`
for an output a run did not write), any other is the file's error
(`_MetadataMismatch`). The run counts them (`Metadata: N file(s) with
something left out, M with an unexpected difference`, `##JXLSUM##`
`metadata_left_out`/`metadata_unexpected`). Measured on the owner's real
files (TIFF16_varied, TIFF_scans_varied, silverfast_xmp, JPEG_varied,
PNG_varied, every route): the verifier's own blind readings were fixed
first, so no real file has an unexpected difference. Pinned by
`tests/test_crossfix_r124_metadata_enforced.py` and
`tests/test_crossfix_r124_free_tail.py` (hostile folders, real codecs).
The check of round 124 (2026-12-10) found #1005–#1013, fixed in the same
version: `tests/test_crossfix_r124_checker_fixes.py`.

| # | Bug | Script | Status |
|---|---|---|---|
| 995 | U-29 (D-5): the metadata check only counted. An output that lost a maker note, a caption or its profile still let its source be deleted or replaced in place. Each difference is now declared, reported (the source kept) or the file's error, in the four scripts' gates and in the recompressor's in-place swap; an existing output (`--delete-skipped`) is judged too and keeps its source. | all four backends, jxl_photo_common.py | Fixed |
| 996 | D-12: an ExifTool older than 12.71 has no `NoMandatory` option and adds the tags the EXIF standard calls mandatory to every block it writes, without a word. The run warns once and the check reports those tags (the source kept); the setup's minimum is 12.71. | jxl_photo_common.py, jxl_photo.py | Fixed |
| 997 | M-3 of round 119's check: a maker note ExifTool rebuilt passed when ExifTool read anything of it in the output: values it no longer reads were not counted. A value lost is now a difference, except what a rebuild drops on purpose (`PreviewImage`, `ThumbnailImage`, `JpgFromRaw`, `OtherImage`, `ContrastCurve`) and the preview offsets; a note ExifTool reads on neither side with other bytes is reported, the source kept (nothing tells a rebuild from damage: a real Sony note whose PrintIM ExifTool drops), and one with the source's size and directory whose values changed in place is a difference (the same bytes, a SilverFast blob, pass). | jxl_photo_common.py, jxl_tiff_decoder.py | Fixed |
| 998 | N-10 of round 120's re-check: the EXIF editor's free tail took a maker note's end as its declared size, while a Nikon note that counts from its own TIFF header points past it (a preview, four SHORTs "14 0 0 0"): those bytes were written over. The tail now starts after everything a note points at. Never released. | jxl_photo_common.py | Fixed |
| 999 | N-3 of round 121's check: a Canon DPP JPEG (an XMP property written twice) has its XMP copied by name, and the values ExifTool writes back differently (`4.97604661319388` as `4.99999992042916`) were said nowhere. They are reported for that file (`_XMP_BY_NAME`): the source is kept. | jxl_jpeg_transcoder.py, jxl_photo_common.py | Fixed |
| 1000 | The transcoder's lossy delete gate counted a PSNR of 20 dB as "the same picture" at any distance. Its floor is 25 dB (`VERIFY_LOSSY_MIN_PSNR`). | jxl_jpeg_transcoder.py | Fixed |
| 1001 | R-2 of dev23: the encoder's delete gate checked the `jxlphoto-tagbox` mark of page 0 only: a later page whose mark disagreed with its box (or had no box) let the TIFF go. Every page is checked. | jxl_tiff_encoder.py | Fixed |
| 1002 | A PNG exported through ImageMagick (a colour conversion, a resize, a JPEG turned back to its stored orientation) held a `tEXt` chunk for every property ImageMagick read (`exif:*`, `xmp:*`, `crs:*`, `Raw profile type icc`) and an `orNT` chunk, next to the real EXIF and XMP: 148 such chunks on 52 of 71 real exports. Every text chunk and `orNT` is taken out before the metadata copy. | jxl_jpeg_transcoder.py | Fixed |
| 1003 | A derivative or re-encode of a lossless JPEG archive (`--jbrd-policy convert`) whose profile lives only in the codestream got cjxl's colour encoding for it and no copy of the profile's bytes (22 of 67 real archives). It now carries `jxlphoto-iccprofile`, as the transcoder's lossy JXLs do (#975). | jxl_recompressor.py | Fixed |
| 1004 | The check read as differences what was none, on the owner's real files: a later TIFF page without XMP of its own (it takes page 0's), the decoded TIFF's single XMP packet, a grey page that inherits no RGB profile, libjxl's and the toolkit's own profiles of an encoding (a gamma included), a PNG's `gAMA`, an ICC blob in a codestream (now read back with djxl), the gain-map XMP the transcoder removes (#645), a JPEG's IPTC record carried whole as the 33723 token, an IPTC record only in the EXIF (ExifTool's `IPTC2`, also inside a TIFF's Photoshop block), an EXIF block the raw reader refuses on both sides that is the same block, an XMP packet stored in UTF-16 (the reader cut its last character), a PNG gamma of 1.0 (cjxl's linear transfer), a PNG whose colour is in `sRGB`/`cHRM`/`cICP` chunks (carried as tokens), the decoder's own JPEG preview page, a TIFF's layout tags of another image, the orientation a recompressed copy keeps in its `jxlphoto-orientation` token, a split written before `jxlphoto-pages`, a JPEG whose EXIF IFD0 holds a TIFF's layout tags, profile and IPTC record (they land in the decoded TIFF's own tags; a TIFF tagged with that profile instead of the codestream's encoding is reported), and a PNG's IPTC record in ImageMagick's `Raw profile type iptc` chunk, carried whole as its token. Each would have been an error under enforcement. Never released. | jxl_photo_common.py | Fixed |
| 1005 | B-1 of round 124's check: the decoder's `--delete-skipped` judged page 0 of an existing multi-page TIFF only: a later page that lost or changed a tag let the JXLs go. Every page of the TIFF is compared with its JXL. Never released. | jxl_tiff_decoder.py | Fixed |
| 1006 | M-1 of round 124's check: a maker note of the source's size passed whenever ExifTool read the same values in it: one offset out of range, the last byte of a value or a letter of a text changed in place passed (a real Olympus note). With the same size, the note must now be the source's bytes or ExifTool's own copy of them (`exiftool -b -MakerNotes` of the source: ExifTool repairs a malformed note at the same size, a Casio entry of count 0, a Panasonic note another program wrote over), apart from the offsets moved with it; anything else is a difference, whatever ExifTool reads. A note ExifTool rebuilt (another size) is still judged by ExifTool's reading of both: a known limit. Never released. | jxl_photo_common.py, jxl_tiff_decoder.py | Fixed |
| 1007 | M-2 of round 124's check: the decoder's `basic` route (a JXL with no profile in its XMP) wrote a lossy JXL that keeps its profile as a blob in its codestream (the transcoder's JXL of a JPEG or PNG with a phone's or a scanner's own profile) as djxl gives it: linear sRGB numbers with djxl's linear sRGB profile, not the photo's own profile. It is now converted to the JXL's own profile, as the roundtrip route does. The difference's words say what it means: "the output holds another colour profile than the JXL's own". [Known issues](../known_issues.md). | jxl_tiff_decoder.py, jxl_photo_common.py | Fixed |
| 1008 | M-3 of round 124's check: an output an older version wrote, before its route wrote the EXIF as stored, kept its source for what that version's ExifTool copy changed without changing a value: the mandatory tags ExifTool adds (`ExifVersion`, `ColorSpace`, ...), a rational written with other numbers for the same value, a SHORT for a LONG, a GPS position in degrees and minutes written in seconds, a text without its trailing spaces. Those pass on such an output (its `xmpMM:History` names the version), each a measured case; anything else, a lost tag included, still keeps the source. Never released. | jxl_photo_common.py | Fixed |
| 1009 | N-2 of round 124's check: a lossy JXL the transcoder wrote that decodes below its 25 dB floor only kept its source. It is now the file's `ERROR` (exit 1), the source kept and the JXL left for a look. Never released. | jxl_jpeg_transcoder.py | Fixed |
| 1010 | N-1 of round 124's check: a route name the metadata check did not know was not enforced. It is now enforced (fail closed). Never released. | jxl_photo_common.py | Fixed |
| 1011 | N-5 of round 124's check: the encoder's "not carried" passed any difference of a TIFF that had something not carried. It passes only the tags the encoder named. Never released. | jxl_photo_common.py, jxl_tiff_encoder.py | Fixed |
| 1012 | N-6 of round 124's check: an existing JXL whose XMP the writing run had to copy by name (a Canon DPP JPEG) was "unexpected" at the next run's `--delete-skipped`. The run asks the source again and calls it "left out". Never released. | jxl_jpeg_transcoder.py | Fixed |
| 1013 | N-10 of round 124's check: a maker note zeroed in the output was told in the words of the PrintIM block ExifTool drops. Only a difference inside the source's PrintIM block (and its entry's offset) is that drop; anything else has its own words. Never released. | jxl_photo_common.py | Fixed |

## Round-122/123 — counters, fail-open leftovers and a PNG's chunks (2026-12-09)

Rounds 122 and 123 of the cross-review fixes, merged (plan
`AI_tools/jxl-photo/261207_Fable_plan_crossreview-fixes.md`, items U-27,
U-31, U-33, U-34, U-16 and U-26; round 121's check M-1, N-1, N-2, N-5). A
file reported written whose staged copy is gone when its folder leaves
staging is an error in every mover (it was a WARNING counted as success).
Every path that decides to overwrite or delete asks `_path_state` (common):
"absent" only for a path that is not there; one that cannot be looked at is
the file's error or a KEEP, never "absent" (`os.path.exists` says False on
any error); `tests/test_crossfix_r122_counters_residues.py` refuses an
`.exists()` in those functions. The transcoder's `--icc-profile` file goes
to ImageMagick as a copy with a fixed name; the wizard's setup download and
settings reset touch only files they made (`.bak`, `.bak2`, ...). A PNG ->
JXL carries the chunks a JXL has no place for (pHYs, tIME, sBIT, bKGD, a
text chunk that is not EXIF/XMP: up to 4 KB) and its colour chunks as
`jxlphoto-pngchunk` tokens, and its chunk list as `jxlphoto-pngchunks`; a
faithful PNG export puts them back and takes out the colour chunks djxl
writes that the PNG did not have (the owner's decision D-4). An XMP block
ExifTool refuses is copied by name, `--compress-metadata` holds on the
lossy route, and the marks of the last command are read back. The
recovered JPEG keeps the `.jpg` name (D-10: documented). The owner's
decisions of 2026-12-09: the lossy master's round-trip floor goes by its
distance (U-30, D-7: `_LOSSY_PSNR_FLOORS`, common), and a TIFF page's private
tags and Photoshop block over 4 KB ride in the toolkit's tag box (U-17,
D-9 b: a `uuid` box, `TAGBOX_UUID`, written by the encoder, read back by the
decoder byte for byte, compared by the verifier and by both delete gates,
carried by a recompression, never by a derivative). After the round's check
(B-1, M-1, M-2, N-2, N-5, N-7): the master names its tag box with a
`jxlphoto-tagbox` mark (the SHA-256 of its records), and every gate that
decodes, replaces, recompresses or deletes holds the box against it
(`_tagbox_state`, `_tagbox_mark_problem`, `_tagbox_carry_problem`, common).
Pinned by `tests/test_crossfix_r122_counters_residues.py`,
`tests/test_crossfix_r123_png_chunks.py`,
`tests/test_crossfix_r123_tag_box.py` and
`tests/test_crossfix_r123_tag_box_mark.py` (hostile folders, real codecs, the
owner's PNGs and Photoshop TIFF when present).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 978 | U-27: a page or file whose staged output was gone when its folder left staging was logged `KEEP (staging file missing)` and counted as written: "0 errors", exit 0, nothing in the folder. It is an ERROR now (`STAGING FILE MISSING`), in the summary, `##JXLSUM##` and the exit code. | jxl_tiff_encoder.py, jxl_tiff_decoder.py, jxl_jpeg_transcoder.py | Fixed |
| 979 | U-31: the paths that decide to overwrite or delete read an output that cannot be looked at (`os.stat` refused) as absent: the decoder's swap check took an unreadable TIFF for "still absent", the overwrite guards left it out of the provenance check, a worker wrote over it. It is the file's error or a KEEP now (`_path_state`). | all four backends | Fixed |
| 980 | U-31: a source whose size and date could not be recorded when it was read counted as unchanged at the swap. It counts as changed. | jxl_photo_common.py | Fixed |
| 981 | U-33: `--icc-profile <file>` was handed to ImageMagick by its name, which ImageMagick was believed to read as a pattern, `Printer [v2].icc` opening `Printer 2.icc` beside it (checked again on 2026-12-22: it does not; the copy does no harm). The profile goes as a copy with a fixed name in the file's temp folder. | jxl_jpeg_transcoder.py | Fixed |
| 982 | U-34: the setup download wrote over and then deleted a file of the archive's name (and its `.part`) in the tools folder, and removed a folder named `<unit>-<version>.tmp`; the settings reset wrote over an earlier `.bak`. Each now uses names of its own. | jxl_photo.py | Fixed |
| 983 | U-16 (D-4): a PNG -> JXL kept a PNG's pHYs, tIME, sBIT, bKGD and text chunks nowhere (the PNG was kept for them), and a PNG export of the JXL got colour chunks the PNG never had (sRGB + gAMA + cHRM, or a profile djxl made for a gamma). They ride as tokens and come back; what does not fit 4 KB stays left out. | jxl_jpeg_transcoder.py | Fixed |
| 984 | Round 121's check M-1: a JPEG whose XMP packet ExifTool refuses (NULs, not XML, cut, a wrong closing tag) was an error since 2.31.1-dev22. Its XMP is copied by name (dev21's copy), an INFO line says so. | jxl_jpeg_transcoder.py | Fixed |
| 985 | Round 121's check N-1: `--compress-metadata` no longer made the lossy route's EXIF Brotli. It does again. | jxl_jpeg_transcoder.py | Fixed |
| 986 | Round 121's check N-2: only a "[minor]" warning was taken for an XMP write ExifTool left out; "Invalid XMP" and "Error parsing XMP" are too, and the marks the last command writes are read back from the file. | jxl_jpeg_transcoder.py | Fixed |
| 987 | U-17 (D-9 b): a TIFF page's private tags over 4 KB and its Photoshop image resources over 4 KB (Lightroom's and Photoshop's, with a preview) never reached the JXL, and every delete gate held such a TIFF. They ride in the toolkit's tag box (a `uuid` box, up to `PRIVATE_TAG_BOX_MAX_BYTES`, 64 MB each), come back into the decoded TIFF byte for byte, and the box is compared with the TIFF before a delete (missing, unreadable or different: KEEP). The IPTC of such a block rides as a 33723 token only when the box cannot carry the block. Layers (37724) stay out. | jxl_tiff_encoder.py, jxl_tiff_decoder.py, jxl_photo_common.py | Fixed |
| 988 | U-30 (D-7): the lossy round-trip check of a master took 20 dB of PSNR at every distance, a margin that a d=0.05 master never comes near. The floor goes by the distance: 32 dB up to 0.1, 25 up to 0.25, 22 up to 0.5, 20 above (`_LOSSY_PSNR_FLOORS`, never below `VERIFY_LOSSY_MIN_PSNR`). | jxl_tiff_encoder.py, jxl_recompressor.py, jxl_photo_common.py | Fixed |
| 989 | The round's check B-1: a JXL exported to a 16-bit PNG with `--delete-source` was deleted when its tag box held the TIFF's Photoshop block: the gate looked at the `jxlphoto-tifftag` tokens only. A master with a tag box (or its mark, or a box that cannot be read) is kept: a PNG has no place for those tags. | jxl_jpeg_transcoder.py | Fixed |
| 990 | The round's check M-1: the recompressor had no gate on the tag box: a re-encode that lost it, or held other bytes, replaced the master in place or let `--delete-source` delete it, exit 0. The new file must hold the source's box and its mark (a derivative neither), checked after its last change, before an in-place swap and in the delete gate (`--delete-skipped` too); else the file's error. | jxl_recompressor.py, jxl_photo_common.py | Fixed |
| 991 | The round's check M-2: a tag box removed, emptied or changed with a valid digest of its own (`exiftool -all=` removes it) was accepted, and the decoder deleted the JXL. The encoder writes a `jxlphoto-tagbox` mark with the box; a mark without its box, a box without its mark or with other records is the group's error, the JXL kept; the encoder's gate and the verifier check the same. | jxl_tiff_encoder.py, jxl_tiff_decoder.py, jxl_photo_common.py | Fixed |
| 992 | The round's check N-5: the decoder's gate looked for a JXL's tag box tags on any page of the TIFF. It compares the page that JXL was written into. | jxl_tiff_decoder.py | Fixed |
| 993 | The round's check N-2: an output that could not be looked at was taken for "no output" before a write (and its partial deleted after a failed one), and a move out of staging read an unreadable staged file or output name as absent. Both ask `_path_state`; such a file is kept and the move does not begin. | jxl_photo_common.py, jxl_jpeg_transcoder.py | Fixed |
| 994 | The round's check N-7: a PNG with `sBIT` under 8 (a 6-bit JXL) was exported as a 16-bit PNG, where its 8-bit `bKGD` had no place. A master of 8 bits or fewer is exported as an 8-bit PNG (as the PNG it came from). | jxl_jpeg_transcoder.py | Fixed |

## Round-121 — the transcoder writes EXIF and XMP as stored (2026-12-09)

Round 121 of the cross-review fixes (plan
`AI_tools/jxl-photo/261207_Fable_plan_crossreview-fixes.md`, items U-12,
U-15, U-25 and the transcoder's part of U-19, U-20, U-22). Every lossy
output of the transcoder -- a JPEG or PNG converted to JXL with
`--force-convert`, a JPEG or PNG exported from a JXL, a derivative -- gets
its source's EXIF block as stored (the JPEG's APP1, the PNG's `eXIf`, the
JXL's Exif box: `_source_exif_blob`, written with `-api NoMandatory=1
-Exif<=` in the file's LAST ExifTool command, `_ExifPlan`), after the copy
cjxl or djxl wrote is taken out (`_drop_exif_boxes`, and the always-run
`_drop_djxl_png_profiles` / `_drop_jpeg_codec_metadata`). The export's
EXIF edits (the orientation of #623, IFD1 and the sizes of A-036, a
resize's sizes, the InteropIndex of a colour conversion) are made in the
block with round 120's editor (`_exif_block_edited`, which gained the
orientation and the Interop clear); one it cannot make, or a block larger
than a JPEG's APP1 for a JPEG, goes the old way (ExifTool after the block,
or the tag copy: INFO lines). A final command ExifTool refuses on the block
route is run once more with the tag copy, `_verify_exif_kept` after it.
The XMP is copied as ONE block (`-tagsfromfile <src> -XMP`; a JPEG's
Extended XMP merged in Python into one packet, `_jpeg_xmp_merged`, which
refuses a GUID whose MD5 does not match); an XMP too large for a JPEG
segment falls back to the copy by name. A JPEG's IPTC record rides whole
as `jxlphoto-tifftag:33723` and a profile cjxl turned into an enum as
`jxlphoto-iccprofile`. The second encode of #639 is gone: a JPEG whose
maker notes ExifTool cannot parse (Nokia N73, HTC Desire 626) converts in
one encode with its block. Pinned by
`tests/test_crossfix_r121_transcoder_metadata.py` (a hostile folder with
`%`, `[ ]`, Japanese and a path past 260 characters; real codecs; the
owner's JPEGs when present) and the rewritten
`tests/test_lossy_jpeg_malformed_metadata.py`, 32 of whose tests fail on
72ebcca; round 117's findings C-1, C-2b and C-4c are positive tests now.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 972 | U-12/C-1: the lossy JPEG → JXL and every export had ExifTool rewrite the EXIF after cjxl or djxl wrote it, which rebuilt a maker note it can parse and dropped what it does not read (a Nikon's `ContrastCurve`, 578 bytes, and the `PreviewImage` of its PreviewIFD). The block is now written as stored, last. | jxl_jpeg_transcoder.py | Fixed |
| 973 | U-15/C-2b/C-4c: the XMP was copied by name (`-xmp:all`): values came back in ExifTool's form (`exif:FNumber` `283/100` written again from its number), and a namespace ExifTool cannot write (`acme:Roll`) was left out. The XMP is now one block; a JPEG's Extended XMP is put back together. | jxl_jpeg_transcoder.py | Fixed |
| 974 | U-19/U-20/U-22 (the transcoder's part): an export's EXIF was copied tag by tag (`-exif:all#`): the tags the standard calls mandatory were added (`YCbCrPositioning` in a PNG's export), the InteropIFD of a PNG was lost, rationals rewritten. The block now goes as stored, the export's own edits made in it. | jxl_jpeg_transcoder.py | Fixed |
| 975 | U-25: a lossy JPEG/PNG → JXL whose profile cjxl turned into its own colour description (sRGB, Display P3, a grey gamma) kept no copy of the profile: an export or a decoded TIFF got djxl's equivalent profile, not the original bytes. The JXL now carries `jxlphoto-iccprofile`. | jxl_jpeg_transcoder.py | Fixed |
| 976 | A lossy JPEG → JXL carried the JPEG's IPTC only as the fields #865 fills into the XMP: the record itself (fields with no XMP twin, a second record) was lost. It now rides as `jxlphoto-tifftag:33723`, the encoder's form (decision #21). | jxl_jpeg_transcoder.py | Fixed |
| 977 | #639's way: a lossy JPEG whose EXIF ExifTool calls malformed was encoded twice (the second time without cjxl's EXIF, the EXIF copied tag by tag after), a rotated one was an error, and one whose maker notes ExifTool cannot parse was an error naming `--force-transcode`. Such a JPEG now converts in one encode with its block as stored. | jxl_jpeg_transcoder.py | Fixed |

## Round-120 — the recompressor writes the master's EXIF as stored (2026-12-08)

Round 120 of the cross-review fixes (plan
`AI_tools/jxl-photo/261207_Fable_plan_crossreview-fixes.md`, item U-18 and
the recompressor's side of U-28 / decision D-8). A re-encode, a derivative
and an in-place replacement get the source JXL's EXIF block as stored
(read in Python, `_exif_blob_of`, written with `-api NoMandatory=1
-Exif<=`), after cjxl's own copy of it is taken out of the new file
(`_drop_exif_boxes`). The block is always the LAST write; the run's own
EXIF edits (the orientation reset of #623, a derivative's sizes,
`--encode-tag software`) are made in it first, raw, in Python, every byte
of the source's block where it was (`_exif_block_edited`): the round's
check found that letting ExifTool make them after the block lost 5 of 70
real JPEG archives as resized derivatives (maker notes or an IFD0 it calls
minor errors) and rebuilt the maker notes it could parse (M-1, M-2). A
block that would outgrow a JPEG's EXIF segment once edited uses its
unreferenced tail -- zeros, or the IFD1 thumbnail it drops, never another
byte (the re-check's M-3: data past a Nikon maker note was written over) --,
else ExifTool edits it as before. A source whose Exif
box cannot be read is the file's error (an in-place group is left as it
was); an empty one is no EXIF. New flag `--exiftool-ignore-minor` in the recompressor (the
decoder's, since v2.26.0, D-8): ExifTool's `-m` for that last case, refused with
`--delete-source` and in place (exit 2; the wizard refuses it before the
HHMM from the option, the expert flags and the script's setting). Pinned by
`tests/test_crossfix_r120_recompressor_exif.py` (a hostile folder with `%`,
`[ ]`, Japanese and a path past 260 characters; real codecs; the owner's
masters when present), which fails on 8c1c23c but for its guard of a
master without EXIF.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 971 | U-18/B-2a: the recompressor copied the source's EXIF tag by tag with ExifTool (`-exif:all#`, `-ExifByteOrder<ExifByteOrder`): rationals came back with another denominator (`10/2500` as `1/250`, a camera's `WhitePoint`, signed rationals, GPS), the tags the standard calls mandatory were added, and tags ExifTool does not know (a master's or a third-party JXL's 65000+ private tags in IFD0) were left out or moved into the ExifIFD under a name (`Lens`); an in-place replacement left that EXIF as the only copy; a turned JPEG's quarter turn wrote its LONG sizes as SHORTs, `--encode-tag software` cut a firmware's padding spaces, and a maker note ExifTool knew was rebuilt. The block is now written as stored, the run's own edits made in it. | jxl_recompressor.py | Fixed |

## Round-119 — the decoder writes each page's EXIF as stored (2026-12-08)

Round 119 of the cross-review fixes (plan
`AI_tools/jxl-photo/261207_Fable_plan_crossreview-fixes.md`, items U-14,
U-21, U-23, U-24 and the decoder's side of U-19 and U-22; decision #18
revoked). Each page of a decoded TIFF gets its JXL's EXIF block as stored,
written in Python after tifffile's pixels and before ExifTool
(`_tiff_patch_page`, common: the page's directory written again at the end
of the file, its EXIF, GPS and Interop directories after it, the pointer
to it changed last, every page and value read back, the file put back as
it was on any failure); page 0's maker note is copied by ExifTool, a later
page's is moved with its offsets or left out (`jxlphoto-reduced:exif`, the
JXL kept); a maker note that does not land whole is the file's error. The
cross-review findings B-4a and B-4b are positive tests now. Pinned by
`tests/test_crossfix_r119_decoder_raw_tiff.py` (a hostile folder with `%`,
`[ ]`, Japanese and a long path; real codecs; II, MM, strips and tiles;
the owner's TIFFs when present), which fails on 474b09c. The round's check
(REJECTED for #966) found #966 to #970, never released, and closed in the
same commit. Pinned by `tests/test_crossfix_r119_checker_fixes.py` (a
hostile folder, real codecs, six camera JPEGs of the owner's when present),
which fails on 44de7f0 but for its two tests of what stays strict, and by
the battery's new "JPEGs -> TIFF" check.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 961 | U-14/B-4a: the pages after the first of a decoded multi-page TIFF got only a fixed list of IFD0 tags (decision #18): their own `Software`, `ImageDescription`, `PageName` and ExifIFD were lost, and page 0 could take EXIF tags of another page (the copy read the group's main JXL). Each page now gets its own JXL's block; a page whose ExifIFD or GPS was page 0's (`jxlphoto-exif:inherited`) gets none, as in the original. | jxl_tiff_decoder.py, jxl_photo_common.py | Fixed |
| 962 | U-21/B-4b: the decoder removed a `Software` or `ImageDescription` the original TIFF held when its value looked like tifffile's default (its clean-up of tifffile's own tags could not tell them apart). The clean-up is gone: tifffile's tags are not in the block, and the patch takes them out. | jxl_tiff_decoder.py | Fixed |
| 963 | U-19/U-22 (B-3a, B-2b), decoder side: the decoded TIFF's EXIF was copied tag by tag with ExifTool (`-exif:all#`), which rewrote rationals with another denominator, added the tags the standard calls mandatory (`ExifVersion`, `ComponentsConfiguration`, `FlashpixVersion`, `YCbCrPositioning`, `ColorSpace`) and left out the ones it does not know; the restored private tags needed exclusions and a copy of their own (`_restored_tag_exclusions`, `_restored_tag_exif_copy`, now run only by the tag-by-tag fallback). The block is written as stored; ExifTool runs with `-api NoMandatory=1`. | jxl_tiff_decoder.py | Fixed |
| 964 | U-23/B-3b: a page without a resolution came back with tifffile's 1/1 and no unit. The patch takes 282, 283 and 296 out when the block does not have them. | jxl_tiff_decoder.py | Fixed |
| 965 | U-24/B-5: a `SampleFormat` of 4 (void) came back absent (read as 1). The encoder keeps 339 in the master's block when every value is 1 or 4 and one is 4, and the decoder writes it back when its count is the page's samples. | jxl_photo_common.py, jxl_tiff_decoder.py | Fixed |
| 966 | The check's B-1 and N-3: the decoder refused page 0's maker note whenever ExifTool had REBUILT it on its copy into the TIFF (values reordered, padding gone, a preview kept outside the note not carried): fourteen camera JPEGs (Canon, Nikon, Olympus, Pentax, Ricoh, Casio, Sony, Panasonic) -> JXL -> TIFF became METADATA COPY FAILED, and a note whose inner offsets could not be found passed unjudged. A page-0 note that is neither moved with its offsets nor the same bytes in place is now judged by ExifTool's reading of both files (`_maker_note_readings_problem`: no value read on both sides may differ but an offset, a preview's size or Olympus's `PreviewImageValid`; none read in the TIFF, or a reading that fails, is the file's error); the same bytes with offsets now pointing outside the note stay an error without a reading. | jxl_tiff_decoder.py | Fixed |
| 967 | The check's M-1: IFD0 tags of a JPEG's EXIF that describe another kind of image (`YCbCrSubSampling` 530, the old JPEG tables 512 and 515-521, `FreeOffsets`/`FreeByteCounts` 288/289) were patched into the decoded TIFF: tifffile then refused the page (530) or ExifTool the file (519-521), and a JXL that 2.31.1-dev19 decoded failed. They are never patched (`_PATCH_FOREIGN_LAYOUT_TAGS`), as ExifTool never wrote them. | jxl_tiff_decoder.py | Fixed |
| 968 | The check's M-2: a later page's maker note whose offsets count from its own start and that has no TIFF header (Pentax's) could be moved with its offsets shifted as if they counted from the TIFF's, and pass the check. `_maker_note_moved` refuses a note whose every offset would also make sense counted from its own start; such a note is left out (`Not carried`, `jxlphoto-reduced:exif`, the JXL kept). | jxl_photo_common.py | Fixed |
| 969 | The check's N-4: a later page marked `jxlphoto-exif:inherited` whose group has no readable page 0 lost its own ExifIFD and GPS (every directory was taken for inherited). With no page 0 to compare with, the page's directories are written. | jxl_photo_common.py | Fixed |
| 970 | The check's N-9: a tag with a pointer's code (513, 514, ...) inside an ExifIFD, GPS or Interop directory (a phone's JPEG) failed the page's patch, and the file. It is left out and said (`Not carried into the TIFF`). | jxl_tiff_decoder.py | Fixed |

## Round-118 — the encoder writes the TIFF's EXIF as stored (2026-12-08)

Round 118 of the cross-review fixes (plan
`AI_tools/jxl-photo/261207_Fable_plan_crossreview-fixes.md`, items U-13,
U-19 and U-22 (encoder side), U-20, A-3b of U-18, U-28; decisions D-6 and
D-8), with the round 117 checker's R-1 to R-6 and B-2a, which complete
#954 (the check now sees a renamed XMP property once, skips the structure
keys in its text pass, takes a valid empty packet for no XMP, runs its
structure-token rules from the table that documents them and holds the
group, thumbnail, scan and provenance tokens to the TIFF). The
cross-review findings A-2a, A-2b, A-3a, A-3b, A-4a, A-4b and B-2a are
positive tests now. Pinned by `tests/test_crossfix_r118_encoder_raw_exif.py`
(hostile folders with and without `%`, real codecs, II, MM and BigTIFF,
the owner's TIFFs when present), which fails on af6bc1b but for its
`exiftool -validate` guard. The round's check (ACCEPTED WITH FIXES) found
#959 and #960, never released, and closed in the same commit: the check's
own false positive on a later page's `jxlphoto-origin` (M-1: it read the
page's XMP, the encoder reads the file's), the EXIF's byte order not
compared (N-1), `jxlphoto-exif:inherited` on a page 0 not seen (N-2), and
Windows' `Padding` allowed to go whatever it held (N-3: now only its own
signature and zeros). Pinned by `tests/test_crossfix_r118_checker_fixes.py`
(hostile folders with and without `%`, real codecs, the owner's E990, Zf
and padding TIFFs when present), which fails on 12edcdb.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 955 | U-13/U-19/U-20/U-22/A-3b: the encoder copied a TIFF's EXIF tag by tag with ExifTool, which rewrote values (Make's trailing spaces, rationals, an ExifVersion), added the tags the standard calls mandatory (ColorSpace, ExifVersion, YCbCrPositioning, ComponentsConfiguration, FlashpixVersion) and left out the tags it does not know (an unknown ExifIFD tag, IFD0's SampleFormat, PageName, private tags it read as EXIF tags of another meaning), all with exit code 0; the check of round 117 counted 3-7 such differences on every real master. The block is now built in Python from the page's own directories and written whole (`_exif_blob_from_tiff_page`, `-api NoMandatory=1 -Exif<=`); the maker note is copied after it, and a tag the block cannot hold is said per file and keeps the TIFF. | jxl_photo_common.py, jxl_tiff_encoder.py | Fixed |
| 956 | D-6: a later page of a multi-page TIFF without an ExifIFD or GPS of its own got none (or another page's). It now gets page 0's, and the master says so (`jxlphoto-exif:inherited`, taken out by the decoder and by a derivative). | jxl_tiff_encoder.py, jxl_tiff_decoder.py, jxl_recompressor.py | Fixed |
| 957 | U-28/D-8: a TIFF whose maker note ExifTool cannot parse (`[minor] Maker notes could not be parsed`) was an error and got no JXL: once the copied EXIF held that maker note, ExifTool refused every later write to the master. The EXIF writes now come last, and a maker note ExifTool cannot copy cleanly (a warning, a failed copy, another reading back) goes in as stored, with a WARNING. | jxl_tiff_encoder.py | Fixed |
| 958 | B-2a: the recompressor's metadata copy, and the copy from a TIFF in a folder with `%` in its name (`_exiftool_source`), added the EXIF tags the standard calls mandatory (ColorSpace 65535 on an Adobe Camera Raw master). Both pass `-api NoMandatory=1`. | jxl_photo_common.py, jxl_recompressor.py | Fixed |
| 959 | B-1 of the round's check: a maker note whose inner offsets count from the TIFF header (Nikon's first kind, Olympus "OLYMP", Canon, Sony...) could land with them pointing outside it. In a folder whose path has a `%`, the copy through `_exiftool_source`'s container wrote nothing for a page that inherits page 0's ExifIFD and has no Make (the owner's Nikon E990), and the note went in raw at another offset: 13 of its 14 offsets pointed outside it, and the check said 0 differences (same bytes). The `%` path now reads the note through a hard link (or a copy) of the TIFF with a plain name, the same command as any other folder; a raw note goes at its own offset, anywhere only when no offset inside it depends on its place, else it is left out and the TIFF kept; the check counts the offsets that now point outside a moved note and compares the note's reading when its bytes are unchanged. Never released. | jxl_photo_common.py, jxl_tiff_encoder.py | Fixed |
| 960 | M-2 of the round's check: #958's `-api NoMandatory=1` in the recompressor made every derivative of a master that has them lose `YCbCrPositioning` and `ComponentsConfiguration` (a group copy leaves them out; ExifTool used to rebuild them as mandatory). Copied by name now. Never released. | jxl_recompressor.py | Fixed |

## Round-117 — every output read back: the metadata check, report mode (2026-12-08)

Round 117 of the cross-review fixes (plan
`AI_tools/jxl-photo/261207_Fable_plan_crossreview-fixes.md`, the base of
U-29). One function in the common module (`_metadata_diff`) compares an
output with its source by reading both files: the EXIF directories raw
(type, count and bytes, both ways), ONE ExifTool reading for XMP, IPTC,
Photoshop and the maker note, and an inventory (tokens, blocks, ICC, pages,
round 116's segments and chunks). The four scripts call it after each output
(`_metadata_check`) and log one INFO line; no verdict depended on it until
round 124 (`_METADATA_ENFORCE`, #995). Pinned by
`tests/test_crossfix_r117_metadata_verifier.py` (hostile folders, real
codecs): one test per compared unit that changes only that unit (a unit
without one fails the walk over `_VERIFIER_UNITS`), the key format of a real
reading, the three kinds, fail closed, and the cross-review's findings A-2a,
A-2b, A-3a, A-3b, A-4a, A-4b, B-2a, B-4a, B-4b, C-1, C-2b and C-4c as
`xfail(strict=True)` -- the round that fixes each one removes its mark. Every
test fails on 6bc2695. The round's check (ACCEPTED WITH FIXES) found five
blind spots, closed in the same commit, each with a test built from the
check's counterexample that gives an empty list on the first version of the
check: an XMP ExifTool cannot parse read as "no XMP" (M-1), the structure
tokens never compared (M-2), a profile held only in a JXL's codestream (M-3),
XMP values compared as numbers (M-4), a maker note compared only through
ExifTool's reading (M-5: its bytes are now a difference of their own); also a
route the check did not know ("image->jxl", N-9), a field added inside an
XMP struct, a second IPTC record, an XMP or profile too large to load, and an
XMP twin that only starts with the IPTC text.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 954 | U-29 (base): a metadata write counted as done when ExifTool's or cjxl's exit code said so, and no conversion read its output back. ExifTool rewrites the EXIF values it copies, adds the tags the standard calls mandatory and leaves out the ones it does not know, all with exit code 0, so twelve such differences went unseen on four routes (the cross-review's A, B and C parts). Each output is now compared with its source tag by tag and the count is logged; report mode first, the fixes in rounds 118-121, and the verdicts in round 124 (#995). | jxl_photo_common.py (`_metadata_diff`, `_metadata_check`, `_exif_dirs`), all four scripts | Fixed |

## Round-116 — what a conversion leaves out is said per file and keeps the source (2026-12-08)

Round 116 of the cross-review fixes (plan
`AI_tools/jxl-photo/261207_Fable_plan_crossreview-fixes.md`, items U-08,
U-09, U-10 and the delete part of U-16/U-17; decisions D-3 and D-9), with
M-1 and M-5 of the round 114 checker and R-1/R-2 of the round 115 re-check.
One table per format decides what a pixel re-encode carries
(`_JPEG_SEGMENT_POLICY`, `_IRB_POLICY`, `_PNG_CHUNK_POLICY`,
`_PNG_TEXT_POLICY` in `jxl_jpeg_transcoder.py`); anything not listed is left
out, said per file and keeps the source. Pinned by
`tests/test_crossfix_r116_left_out.py` (hostile folders, real codecs; a test
fails when a table entry has no case), which fails on d10a9be but for its two
controls (the lossless route and a camera's MPO are deleted as before).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 948 | U-08: a lossy JPEG → JXL (`--force-convert`) carried the picture, EXIF, XMP, ICC and IPTC only, and with `--delete-source` deleted a JPEG that held a comment (`COM`), JUMBF/C2PA, FLIR, GoPro, FlashPix or Ducky data, a phone's own APP3–APP15 segments or Photoshop resources other than IPTC (saved paths, print settings), without a word. On the owner's 70 varied JPEGs, 18 such files. The segments are now named per file with or without a delete (`Not carried \| <file> \| ...`) and the JPEG is kept (`KEEP (the JPEG holds ...`), on the convert path, `--delete-skipped` and auto mode alike; the lossless archive keeps every byte and deletes as before. Checker M-2: a segment between the scans of a progressive JPEG (a COM or an APPn before a later scan) counts too: the whole main image is walked to its EOI. Checker N-2: one warning line per JPEG, joining the gain map, the data after the picture and the segments. The owner's decision D-3: a Photoshop resolution resource (0x03ED) that is the only one left out and says what the EXIF says (resolution and unit) is carried, an empty `COM`/`APP11` (no byte, or only NUL and whitespace) is not content, and Photoshop's Save for Web block (`Ducky` APP12) is ignored -- the re-check narrowed all three: a `Ducky` only when it holds its Quality record alone, a resolution resource only when it is exactly 16 bytes, unnamed and all four units the EXIF's, an empty segment only up to 4 NUL bytes (whitespace is content, after a PNG's IEND too); on the owner's 70 varied JPEGs that frees seven (four Photoshop-saved files, a Pixel 7a's two-NUL APP11, two Save for Web files). | jxl_jpeg_transcoder.py, jxl_photo_common.py | Fixed |
| 949 | U-09: any MPF index explained the data after the picture, so a stereo pair, a disparity or depth image or an undefined second image was deleted with its JPEG; an index that could not be read, or one followed by other data, did too; and images appended without an index counted as previews even when as large as the picture or announced by the XMP (`Container`, `GDepth`, `GImage`). Now only Large Thumbnails (0x010001/0x010002) whose images cover the tail explain it, and appended images only when smaller on both sides and unannounced; anything else keeps the JPEG. A camera's MPO (Nikon, Panasonic) is deleted as before. Checker M-1: each listed preview must also lie inside the file, be a complete JPEG within its declared size and be smaller than the picture, with only padding around it (before a preview, up to 512 bytes of a camera's fill: a Panasonic TZ10 leaves 200); a gap of other data before a preview, an entry past the end of the file, a "preview" that is not a JPEG or as large as the picture keep the JPEG. | jxl_jpeg_transcoder.py | Fixed |
| 950 | U-10: a PNG → JXL carried the pixels, the colour chunks, `eXIf` and the XMP, and deleted a PNG that held `pHYs`, `tIME`, `bKGD`, text chunks or private chunks without a word (3 of the owner's 9 varied PNGs). Now named per file and kept; a PNG whose chunks cannot be read to the end is kept. Checker N-4: data after IEND is named and keeps the PNG too (cjxl 0.13 refuses such a PNG today). | jxl_jpeg_transcoder.py | Fixed |
| 951 | U-16/U-17 (delete part): the encoder said a TIFF's Photoshop layers, SubIFD images or oversized private tag only in a run that deleted, and when the check itself raised (a page chain it could not read) the TIFF counted as having none and could be deleted. The line is now said once per file in every run, and a check that fails holds the TIFF ("content that could not be checked"; a SubIFD check that fails counts as a SubIFD, and its line says the check failed, checker N-5). | jxl_tiff_encoder.py | Fixed |
| 952 | D-9: a TIFF's Photoshop image resources (tag 34377) larger than 4 KB were left out of the JXL and the TIFF was still deleted (the #620 rule, revoked by the owner for this tag), and DNG private data (tag 50740) likewise. Both now hold the TIFF like layers do. Checker N-1: a 34377 block stored in a type that is not bytes (never carried) holds it too, whatever its size. | jxl_tiff_encoder.py | Fixed |
| 953 | M-1 of the round 114 checker: a lossy JXL that keeps its source's profile as an ICC blob decodes to linear sRGB, so the delete gate could not compare it and kept the JPEG or PNG on every run (3 of the owner's files: a camera's RGB profile, an iPhone 4S display profile, a Mac screenshot). The decode is now converted to the source's profile with littleCMS (imagecodecs, the raw profile bytes) and compared; a conversion that fails keeps the source. The battery requires no such KEEP (M-5). | jxl_jpeg_transcoder.py | Fixed |

## Round-115 — the master's integrity record, and the sBIT tolerance (2026-12-08)

Round 115 of the cross-review fixes (plan
`AI_tools/jxl-photo/261207_Fable_plan_crossreview-fixes.md`, item U-04;
decision D-1), with the checker's R-1 of round 114. A lossless JXL has no
checksum of its own, and djxl decodes most changed bits with exit 0. The fix
is a mark, `jxlphoto-codesum` (`jxl_photo_common.py`: `_codesum_token`,
`_codesum_problem`, `_codesum_refusal`, `_own_codesum_problem`), written by
every pixel encode and checked by every reader before a decode, a swap or a
proof. Pinned by `tests/test_crossfix_r115_codesum.py` (hostile folders,
real codecs), which fails on d29e974 but for its controls.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 946 | U-04: a master with a bit flipped in its codestream (77 of 80 single flips in a lossless master at effort 1 decode with djxl exit 0) was decoded as OK: the decoder wrote a TIFF of the changed picture and, with `--delete-source`, deleted the master; the recompressor in place replaced it with a re-encode of the changed picture; the transcoder exported it and deleted it after a 16-bit PNG; an existing JXL proved its source archived (`--delete-skipped`, adoption). Every JXL encoded from pixels (encoder, recompressor, transcoder; never a jbrd archive) now carries `jxlphoto-codesum:<32 hex>`, the SHA-256 of its codestream (bare, `jxlc`, or the `jxlp` parts joined; not changed by metadata or the order of the boxes), written in the same ExifTool call as the other marks and read back after the last change. A record that names other picture data, or that cannot be checked, is an `ERROR` for a source and a `KEEP` for an output: nothing decoded, replaced or deleted on its word. No record (files written before, `--strip`): as before, counted at the end of the run. A derivative, a re-encode and a TIFF/JPEG/PNG never inherit the master's record. Present in every released version. | all four scripts, jxl_photo_common.py | Fixed |
| 947 | Checker R-1 of round 114: `_significant_bits_reason` allowed one step of difference at any `sBIT`, so a 16-bit PNG with `sBIT` 1 (values 0 or 1) passed against any JXL, and at 2 bits one step was a third of the range. The tolerance now starts at 3 significant bits; below, the comparison is exact. In v2.31.1-dev15 only (not published). | jxl_jpeg_transcoder.py | Fixed |

## Round-114 — damaged JPEGs and PNGs in the transcoder, and the pixels before its deletes (2026-12-07)

Round 114 of the cross-review fixes (plan
`AI_tools/jxl-photo/261207_Fable_plan_crossreview-fixes.md`, items U-02, U-03,
U-06, U-07; decisions D-2 and D-14). cjxl 0.13 encodes a cut JPEG or a PNG
whose checksum fails with exit 0, and the transcoder's delete gate never
looked at the pixels of a pixel encode. The fix is a PNG reader and a JPEG
check in `jxl_photo_common.py` (`_png_structure_problem`,
`_jpeg_structure_problem`, `_image_damage`) and two comparisons in the
transcoder's gate (`_converted_pixels_keep_reason`,
`_exported_png_keep_reason`). Pinned by
`tests/test_crossfix_r114_transcoder_integrity.py` (hostile folders, real
codecs, the owner's fixtures), which fails on 9e0fa73 but for its four
controls (sound files that must be deleted).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 942 | U-02 (C-8a): `--force-convert` of a cut JPEG (60 % of the file, with or without an end marker; a part of its image data cut out or zeroed) was "OK": cjxl's JPEG decoder fills what is missing with grey and exits 0, the integrity check of the JXL passed, and `--delete-source` deleted the JPEG. Before a pixel encode the JPEG is now checked: the end of its main image, cjxl's strict parser (`--lossless_jpeg=1`, effort 1, in a temporary folder) and, with ImageMagick, libjpeg's read (zeros in the image data parse in cjxl without a word; libjpeg says "Corrupt JPEG data"); CMYK, 12-bit, arithmetic and 4:1:1 JPEGs by ImageMagick only. Damage is an `ERROR` (decision D-2), nothing written, the source kept, exit 1. Checker corrections before the tag (B-1 to B-4): the probe stores no reconstruction data (a Motion Photo's 5 MB tail was "too much tail data"); a path of 260 characters or more reaches ImageMagick through stdin; libjpeg's "Invalid SOS parameters for sequential JPEG" is benign; a 4:1:1 JPEG (cjxl cannot rebuild it) goes to ImageMagick; a JPEG cjxl's reader refuses says "cannot be proven whole" (a sound progressive JPEG with a restart marker every row is one). A bit flipped, or a few bytes removed, inside the image data that every decoder accepts is not found (documented). Present in every released version. | jxl_jpeg_transcoder.py, jxl_photo_common.py | Fixed |
| 943 | U-03 (C-8b): a PNG with a flipped bit, an IDAT chunk removed or its middle zeroed was converted and deleted: libpng prints `IDAT: ADLER32 checksum mismatch` and cjxl exits 0, and the transcoder's integrity check of a PNG only looked for `IEND` in the last 64 KB. The PNG is now read whole before a pixel encode (every chunk's CRC-32, IHDR first, PLTE for a palette, IDATs together, the zlib stream inflated to its Adler-32 and to exactly the bytes IHDR asks for, Adam7 included); a damage warning in cjxl's stderr with exit 0 (`ADLER32`, `CRC error`, `Premature end of JPEG`, `Corrupt JPEG data`) is an error too; `_verify_file_integrity` uses the same reader. Present in every released version. | jxl_jpeg_transcoder.py, jxl_photo_common.py | Fixed |
| 944 | U-07: after a pixel encode (`--force-convert`, any distance but a JPEG at 0) the delete gate checked the files, never the picture, so a JXL of the wrong picture (a cut source read as grey, a codec fault) deleted its source (`guide_delete_safely.md`: "No pixel comparison"). The JXL is now decoded (djxl) and compared with the source (imagecodecs), the source turned by the JXL's orientation: pixel-identical when the JXL is lossless, `VERIFY_LOSSY_MIN_MEAN_RATIO` / `VERIFY_LOSSY_MIN_PSNR` otherwise (colour under alpha 0 not compared). What cannot be compared keeps the source with its reason: numpy or imagecodecs missing (decision D-14), a CMYK JPEG, a profile kept as a lossy ICC blob (djxl returns linear sRGB; 3 of 80 test files). Checker corrections (M-2, M-3): an animated PNG is compared frame by frame; a PNG whose `sBIT` says it holds fewer bits is compared at that precision, one step allowed (cjxl keeps those bits only). Present in every released version. | jxl_jpeg_transcoder.py | Fixed |
| 945 | U-06 (C-8c): a 16-bit PNG export deleted its JXL when the PNG had `IEND` in its last 64 KB, so a bit flip, 4 KB zeroed, IDATs removed or a PNG cut with its tail pasted back passed the gate. The gate now proves the PNG whole (the reader of #943), its image data the one the run recorded when it wrote it (`jxlphoto-pixsum`), and its pixels identical to the JXL's decode (an animation frame by frame, through APNG); anything else keeps the JXL. Present in every released version. | jxl_jpeg_transcoder.py | Fixed |

## Round-113 — damaged TIFFs at the encoder's input and the decoder's output (2026-12-07)

Round 113 of the cross-review fixes (plan
`AI_tools/jxl-photo/261207_Fable_plan_crossreview-fixes.md`, items U-01, U-05,
U-11, U-32; reports A-8 and B-8a). tifffile 2026.11.26 pads a cut,
zero-length or out-of-file strip with zeros and reports it, like a cut chain
of pages, only through its logger. The fix is a TIFF reader on the standard
library (`_tiff_structure_problem` in `jxl_photo_common.py`) and a strict
page read that turns tifffile's log lines into an error
(`_page_array_strict`). Pinned by `tests/test_crossfix_r113_tiff_integrity.py`
(hostile folders, real fixtures), which fails on ed31c3b but for its declared
controls.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 937 | U-01 (A-8): a TIFF with a strip cut short, of zero length or past the end of the file, a Deflate strip that does not inflate whole, or a JPEG strip without its start or end marker (checker B-2: libjpeg fills a cut one with grey and tifffile says nothing), was archived: tifffile filled the missing rows with zeros, the JXL held them, and the pixel check compared the JXL with the same padded read, so it passed and `--delete-source` deleted the only full copy's remains. The encoder now checks the structure at planning and before each page is read (the Deflate strips inflated, cached per file), and reads each page with tifffile's log watched; any finding is an `ERROR` ("the TIFF is damaged or cut short (...)"), no JXL, the TIFF kept, exit 1. tifffile's line about a text tag that is neither UTF-8 nor Windows-1252 (a Shift-JIS `ImageDescription`) is not damage (checker B-1: such a sound TIFF, or a JXL carrying that text, was refused). Present in every released version. | jxl_tiff_encoder.py, jxl_photo_common.py | Fixed |
| 938 | U-11 (new in the cross-review, reproduced): a TIFF whose next-page offset points outside the file reads as fewer pages, with no error (tifffile logs "invalid page offset"); a 3-page TIFF was archived as 2 pages and deleted. The chain of pages is now read to its end by the structure check, and tifffile's log lines while the pages are listed are an error. Present in every released version. | jxl_tiff_encoder.py, jxl_photo_common.py | Fixed |
| 939 | U-05 (B-8a): the decoder deleted a JXL when the TIFF it wrote opened and every page read; a page padded with zeros passed. The pixel sum taken before the write was compared only on the skipped-file path. The worker now reads the written TIFF back strictly and compares its pixel sum, and the delete gate deletes only on a match recorded in this run (`KEEP (TIFF failed integrity check)` otherwise). Present in every released version. | jxl_tiff_decoder.py | Fixed |
| 940 | U-32: `_canon_for_compare` turned any sample type into 16 bits, so a float or 32-bit TIFF page and its JXL could be called pixel-identical after both were cast. It now refuses anything but 8 and 16 bits: the check says it could not verify and the source is kept (encoder and recompressor). Since v2.0.0. | jxl_photo_common.py, jxl_tiff_encoder.py, jxl_recompressor.py | Fixed |
| 941 | The transcoder's integrity check of a TIFF read only the last pixel of the last page with tifffile, which pads a cut strip; a TIFF with a strip outside the file passed. It now runs the same structure check first. Since v2.2.0. | jxl_jpeg_transcoder.py | Fixed |

## Round-112 — a profile libjxl refuses, a missing transcoder input, the convert folder's setting (no new version) (2026-12-01)

The small code round before the docs review (plan
`AI_tools/261201_Opus_plan_small-code-round.md`, commit e92e2c8): no new
version, by the owner's call (TOOLKIT_VERSION stays 2.31.1-dev13; it ships in
the next release). The same commit turned the D50 patch off by default and
made the wizard's "Recompressed before" start at `copy`, both decisions, not
bugs ([upgrading](../upgrading.md)). Pinned by
`tests/test_small_code_round_261201.py` (hostile folders, real cjxl), which
fails on 54f63bd but for its declared controls.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 934 | A lossless page whose profile libjxl itself refuses (`JxlEncoderSetICCProfile() failed.`, for example a header illuminant far from D50) was an error: the A-064 retry, which encodes the page once more without the `iCCP` and keeps the profile in the XMP, recognised only the PNG reader's refusal (an `iCCP` line plus `Getting pixel data failed`). `_iccp_refused` now takes libjxl's line alone; libpng's harmless `PCS illuminant is not D50` warning, which every near-D50 profile prints once the D50 patch is off, never counts as a refusal (review R1: with it, a PNG cut for another reason would have been re-encoded without its profile). Completes #858 (A-064, v2.31.1-dev9, not published); before it, every such page was an error. | jxl_tiff_encoder.py | Fixed |
| 935 | A transcoder input path that does not exist ended with exit 1 and a printed `ERROR:` line, where the other three scripts end with 2 (a usage error). It is now `parser.error`, exit 2, the message on stderr; serve mode already refused such a job before `main()`. | jxl_jpeg_transcoder.py | Fixed |
| 936 | Changing `CONVERT_OUTPUT_FOLDER` alone did not move the convert path's output in modes 1 and 3: the setting was only the default of `--output-name`, and that default was read as "not given", so the output stayed in `converted_jxl` or `recovered_jpeg`. The setting is now `""` (the direction's own folder) and a name there, or a typed `--output-name`, is the folder (`_convert_folder_name`). A typed `--output-name converted`, which meant "not given" before, now writes to `converted/` ([upgrading](../upgrading.md)). | jxl_jpeg_transcoder.py | Fixed |

## Round-111 — the wizard's task memory keeps nothing of a delete step left after a dry run (no new version) (2026-12-01)

Review S3 of the wizard's back: a wizard memory change only, no new version
(TOOLKIT_VERSION stays 2.31.1-dev13). Pinned by `tests/test_wizard_back.py`
(`-k t933`, a hostile folder), which fails on 601609f but for its two declared
controls.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 933 | Review S3 of the wizard's back: a `[D]` the user left after a dry run stayed in its task's memory. `[D]` → `[d]` (which saves the job and the task's memory) → back (`[b]` or `<`) to mode 1 → `[r]` kept `last_delete_skipped` and `last_provenance` "adopt" there: the run without a delete carried them over from the save the same job had just made, so the next `[D]` of the task offered them on Enter. Two siblings with the same cause: a `[D]` layout left before a dry run filled the provenance of a later `[D]` run, a guard "off" of a path left the same way filled its guard. Every save of a job ([s], [d], [r]) now builds its task's entry from the memory as the job started (`_task_memory_before`, set by `new_job_flow`'s task page). A sync between two real `[D]` jobs still keeps their answers (rc5, the owner's call). No delete was ever turned on by it (`[D]` and the HHMM stay required). Since v2.31.0-rc5 (#704-#709). | jxl_photo.py | Fixed |

## Round-110 — the wizard's count says where the recovered-copy proof is (no new version) (2026-12-01)

The R8c review's S2: a screen change only, no new version (TOOLKIT_VERSION
stays 2.31.1-dev13). Pinned by `tests/test_wizard_count_progress.py` (a
hostile folder), which fails on v2.31.1-dev13 (f54ea54) but for its declared
control.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 932 | R8c review S2 (A-058, #915): the wizard's file count and its collision walk run the transcoder's finder in process with its logger off, so #915's proof of the recovered copies — every colliding JPEG of the renamed `EXPORT_JPEG_FOLDER` and its original read whole, minutes on a hard disk — left the screen silent. The transcoder offers a hook (`_TWIN_PROOF_PROGRESS`: None in a run, a dry run and a serve job, nothing new in their logs) and the wizard draws `N/total` and the time left at most every `_PLAN_PROGRESS_TICK_S` (3 s) while it plans (`_child_plan_progress`, the hook put back on the way out); a proof shorter than that prints nothing. Never released. | jxl_photo.py, jxl_jpeg_transcoder.py | Fixed |

## Round-109 — messages, the setup and the tests (no new version) (2026-12-01)

Round R9 of the fixes of the 2026-11-30 full audit: words, the `setup` and the
tests only; no conversion, gate, write or argv changes and no new version
(TOOLKIT_VERSION stays 2.31.1-dev13). Pinned by
`tests/test_auditfix_r9_messages.py` and `tests/test_auditfix_r9_setup.py`
(hostile folders), which fail on v2.31.1-dev13 but for their named controls.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 916 | A-114: the encoder's `--help` for `--explorer-thumbnail`, `--scan-distance` and `--thumbnail-mode` was behind the code (`auto` = every output when jxl-thumb is the registered handler; a scan also = no Software tag and no camera EXIF) | encoder | ✅ FIXED |
| 917 | A-117: three gate texts of the JPEG transcoder named the wrong cause (a `--repair-jbrd` hint for an archive that is another JPEG's, "DELETING ... NO provenance check" before a reconstruction that can keep the file, a 16-bit `--format jpeg` refusal that does not say to name PNG) | transcoder | ✅ FIXED |
| 918 | A-118: `--exiftool-ignore-minor` did not log "METADATA WRITTEN UNCHECKED" for maker notes spelled `MakerNoteUnknown` | decoder | ✅ FIXED |
| 919 | A-122: manifest loader and recap texts — Direction compared in lower case, a UTF-16 CSV no longer called "ANSI", Excel's `sep=` line ignored, a tab-separated header refused by name, the recompressor's `Done:` line says `overwrites (incl. copies)` | wizard, recompressor | ✅ FIXED |
| 920 | A-124: the dry run of menu 6 said `N written` for files the real run skips as too small; it says `would be tried` | recompressor | ✅ FIXED |
| 921 | A-125: five wizard texts with the wrong cause (menu 7's rc, rc 1 "Conversion failed", "Repeat last job"'s first question, menu 5's second question, the mode-8 line of the table) | wizard | ✅ FIXED |
| 922 | A-147: a TIFF whose marker could not be read was called "the original master" with "--overwrite" as the way out; the decoder's delete counts now start at 0 in each run | decoder | ✅ FIXED |
| 923 | A-148: the "renamed folder / turn the guard off" hint was printed for refusals that are not about a renamed folder (marks that could not be read, a JPEG archive) | common, encoder, decoder, recompressor | ✅ FIXED |
| 924 | A-151: a `REPLACE FAILED` of the recompressor reached the end-of-run list as just `error`; the `%`-path ExifTool message said only "could not read" | recompressor, common | ✅ FIXED |
| 925 | A-163: a truncated JXL got the "ran out of memory — lower --workers" hint | recompressor | ✅ FIXED |
| 926 | A-080: `setup` `[f]` went on with the report made before the first write (it could offer to remove the entry the step before had just put first); it now looks again after every write | wizard (setup) | ✅ FIXED |
| 927 | A-102: a PATH write that failed left its backup as the newest one, so `[z]` pointed at a no-op (the user scope and the elevated plan) | wizard (setup) | ✅ FIXED |
| 928 | A-103: a `;` inside quotes split a PATH entry, and a fix could write a PATH with an odd quote; the split respects quotes and an entry with an unpaired quote gets no fix | wizard (setup) | ✅ FIXED |
| 929 | A-153: the system plan said "not readable" for an empty value and the user scope wrote it; both scopes refuse it with the same words | wizard (setup) | ✅ FIXED |
| 930 | A-144: tests red on Python 3.9–3.12.6 (argparse, 12-bit TIFF) and two load-sensitive clocks (Ctrl+C, batch stall); a literal `recovered_jpeg` in a test | tests | ✅ FIXED |
| 931 | Review texts: R4-S4 (the recompressor's Ctrl+C reason), R5-S2/S3 (menu 9 → 2 sentence, `-> Optional[bool]`), R8a-S1/D13 (folder names as spelled; a stale comment), R8b (the Ctrl+C line outside the pool; a WARNING for a 233–260 character temp folder with ImageMagick) | all | ✅ FIXED |

## Round-108 — a recovered copy proven by its content (2026-12-01)

Round R8c of the fixes of the 2026-11-30 full audit: the R8b second review's
S1, the owner's call. Fixed with `tests/test_auditfix_r8c_recovered_twins.py`
(real cjxl/djxl/ExifTool, hostile folders), which fails on v2.31.1-dev12 but
for its two declared controls.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 915 | A-058 (#901): a file of the renamed `EXPORT_JPEG_FOLDER` whose JXL another source of the run also makes was taken for this tool's recovered copy by its NAME alone. Another photo of that name there was left out without a word — exit 0, never archived; with the symmetric setup and a sibling recipe folder, the user's original (v2.31.1-dev11 stopped with exit 2 on the duplicate). It is left out only when proven by its content (`_is_recovered_copy`): it has that source's very bytes (asked first), or its MD5 is the checksums.md5 line of that source's archive, bound to the JXL (`_archive_of`). Without a proof (no archive or no line yet, other bytes, a read that fails) it stays a source and the duplicate output check stops the run (exit 2), as in dev11. Only the files that share an output are read (a folder of recovered copies: every copy and its original, on every run). Never released. | jxl_jpeg_transcoder.py | Fixed |

## Round-107 — paths, the tools' own folders, small exit codes, the wizard (2026-12-01)

Round R8b of the fixes of the 2026-11-30 full audit (plan
`261130_Fable_plan_audit-fixes`, findings A-058, A-060, A-066, A-082, A-083,
A-096, A-098, A-138, A-145, A-150, A-156; the owner's points P-04, P-35, P-37
(P-17 checked: no mark changes); the reviews' R5-S1, R5-S4, R5-S5, R6-S5,
R6-S6 and R8a's S6). All four backends, the common module and the wizard;
nothing here touches a delete gate or an overwrite refusal. Fixed with
`tests/test_auditfix_r8b_robustness.py` and `tests/test_auditfix_r8b_wizard.py`
(real cjxl/djxl/ExifTool, hostile folders), which fail on v2.31.1-dev11 but
for their declared controls, and a parity test in `tests/test_common_module.py`.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 897 | A-060: modes 6/7 with the input given RELATIVE from inside the export folder (`cd _EXPORT`, `"TIFF16 [a]" --mode 6`) found nothing, "No JXL files found", exit 0: the marker was looked for in the relative path. `_marker_anchor_index` compares both sides absolute and its callers pass the absolute path's parts. | all four, jxl_photo_common.py | Fixed |
| 898 | A-066: with a relative input, a file whose name starts with `#`, `-` or a space was an error (an ExifTool argfile line read as a comment or an option, cjxl's `Unknown argument`). The input and output are made absolute right after the parse (`_absolute_io`: `os.path.abspath`, never `resolve()`). P-17: no mark changes — the location id was always made from the absolute path. | all four, jxl_photo_common.py | Fixed |
| 899 | A-096: the value of `--icc_out=<path>` never got the `\\?\` prefix: with a temp folder of 233–260 characters every decode that asked djxl for the profile failed "Could not open … for writing". An absolute value that long is prefixed like a positional (never for ImageMagick). | jxl_photo_common.py | Fixed |
| 900 | A-098: the files in a folder whose name ends in a space or a dot (made on macOS/SMB) were left out without a word, exit 0. One WARNING per run names such folders (or files); the exit code does not change. | all four, jxl_photo_common.py | Fixed |
| 901 | A-058 (the owner's P-04): modes 6/7 of the transcoder took the decode's output folder as its own only from `--export-jpeg-folder`, never from `EXPORT_JPEG_FOLDER` set in the script or the settings file: from the third auto run on, the recovered JPEGs and the originals mapped to one JXL and every run ended with exit 2. In modes 6/7 the files of that folder whose JXL another source of the run also makes are left out (`_without_recovered_twins`) — never the folder by its name: in the round's first fix a setup where it is the user's own JPEG folder archived nothing, exit 0 (the rc7 review's R2 again; found by the round's review, never committed). | jxl_jpeg_transcoder.py | Fixed |
| 902 | A-082: the decoder's modes 6/7 did not skip the recompressor's mode 1 and mode 3/5 folders when `CONVERTED_JXL_FOLDER`/`JXL_FOLDER_NAME` were renamed (only the shipped names). Read from its settings, like the other tools' folders. | jxl_tiff_decoder.py | Fixed |
| 903 | A-083: a renamed `CONVERT_OUTPUT_FOLDER` was not among the transcoder's decode folders the encode direction skips in modes 1/3 (only a non-default `--output-name` was). | jxl_jpeg_transcoder.py | Fixed |
| 904 | A-138 (the owner's P-35): the transcoder's `--workers 0` exited 1 with a printed line; the other scripts and every other out-of-range flag exit 2 with the usage. | jxl_jpeg_transcoder.py | Fixed |
| 905 | P-37 (the owner's call): the decoder's summary did not count the original TIFFs it refused to write over, and its exit code (0, by design) did not show them. One WARNING line in the summary, `Refused (N): original TIFFs without this tool's marker`; the exit code stays 0. | jxl_tiff_decoder.py | Changed |
| 906 | A-150: a Ctrl+C during the planning (or while a serve process waited for its next job) ended with 130 and no line in the log, which stopped at "Files found: N". One line, `Interrupted (Ctrl+C) during the planning` (or `while waiting for the next job`); the exit code does not change. | all four, jxl_photo_common.py | Fixed |
| 907 | R5-S1: `--on-downgrade ask` (or the other three policies) typed in the wizard's expert flags reached the recompressor, which had nobody to ask and skipped those files without a word. Refused before the HHMM like the wizard's own 'ask', from the child's parse of the flags (`_flags_ask_policies`). | jxl_photo.py | Fixed |
| 908 | R5-S4: a distance, effort or quality chosen in Settings (menu 9) equal to the wrapper's old Enter value (0.1, 7, 95) was read as "not chosen" at the next start, and a different script setting replaced it. The choice is kept by name (`chosen_defaults`, written only when not empty). | jxl_photo.py | Fixed |
| 909 | R5-S5: the lossy JPEG → JXL distance of the wizard was the literal 0.5 in two places. One constant, `_LOSSY_JPEG_DISTANCE` (the same value: the transcoder has no distance setting). | jxl_photo.py | Fixed |
| 910 | R6-S5: the conversion of a reduced page to sRGB was written twice (the JPEG preview and the rebuilt thumbnail page). One function, `_reduction_to_srgb`; the pages are the same bytes. | jxl_tiff_decoder.py | Fixed |
| 911 | R6-S6: a grey export with a grey profile said "its conversion to sRGB failed" at every decode of its rebuilt thumbnail page (a grey profile cannot go to sRGB). A grey page keeps its values without trying, as both pages always did; no WARNING. | jxl_tiff_decoder.py | Fixed |
| 912 | A-145: functions identical in two scripts (`_has_source_near`, `_planned_pairs`, `emit_summary_json`) were nowhere checked. A test fails on a new one; those three stay on its list (the round's proof tool cannot prove a whole function moved to the common module). | tests | Pinned |
| 913 | A-156: three default values were literal copies of a setting (`process_group_transcode(effort=7)`, `_sane_distance(fallback=0.1)`, `_mode_title(marker="_EXPORT")`): each reads the setting at the call now. No run changes. | jxl_jpeg_transcoder.py, jxl_photo.py | Fixed |
| 914 | R8a review S6: the temp of the Explorer thumbnail box's rewrite was 37 characters longer than its write path, itself a temp (#754's kind). The same name with another uuid, like the other box rewrites (`_box_temp_path`). | jxl_photo_common.py | Fixed |

## Round-106 — gates, deletes, overwrites and what photo-backup reads (2026-12-01)

Round R8a of the fixes of the 2026-11-30 full audit (plan
`261130_Fable_plan_audit-fixes`, findings A-055, A-056, A-057, A-088, A-089,
A-092, A-097, A-112, A-120, A-146; the owner's decisions #13, #14, #15 and
the one of 30/11 (the recompressor's own output folder inside its input); the
reviews' R2-rev, R3-S1, R3-S3, R3-S5, R6-S1, the late review's A-1 and the
should-fix of R7's review). All four backends and the common module. Fixed
with `tests/test_auditfix_r8a_gates.py` and new cases in `tests/test_serve.py`
and `tests/test_settings_overlay.py` (real cjxl/djxl/ExifTool, hostile
folders), which fail on v2.31.1-dev10 but for their declared controls.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 877 | The owner's decision #13 (A-112): a TIFF with no readable page was a WARNING and exit 0 — photo-backup's backup saw a success with no JXL. An ERROR per file, counted in `errors` (exit 1; a dry run still 0); listed apart from the failures as before. | jxl_tiff_encoder.py | Changed |
| 878 | The owner's decision #14: `--serve` ran `--auto-repair-jbrd` (a mode that rebuilds a JPEG archive from a repaired copy). Refused by its flag and by `AUTO_REPAIR_JBRD = True` (`_SERVE_REFUSED_SETTINGS`). | jxl_jpeg_transcoder.py, jxl_photo_common.py | Changed |
| 879 | A-120: a refusal the transcoder prints (`print("ERROR: ...")`) went to NUL in a serve process: the answer said "see the log" and the log did not have it. The first two such lines are the answer's `error` and are logged (`_PrintedErrors`); a single call is unchanged. | jxl_photo_common.py | Fixed |
| 880 | The owner's decision #15: `ON_UNKNOWN`, `ON_REGENERATION`, `JBRD_POLICY` and `KEEP_SMALLER` could be set by the settings file, which a run does not show. Safety settings in the four scripts: ignored with a warning; menu 9 no longer lists them. | all four | Changed |
| 881 | The owner's decision of 30/11: with the recompressor's output folder (of free name) inside its input, every run after the first ended with exit 2 (A-010's refusal). A file there that its marks prove to be the output of one of the run's sources (`_own_output_proof`: same source marks, the source's encode record plus a later encode, or the same record and `srcsum`) is not a source; all or nothing — one file there that is not proven and none is taken out, so the run is refused as before, naming the file and the reason (the review: with only the proven ones taken out, an unproven file whose master did not write was re-encoded in place). | jxl_recompressor.py | Changed |
| 882 | R3-S1: one in-place file whose group marks could not be read held every in-place file of the run, and the line did not name it. Held: that file and the groups of its folder whose declared pages are not all there and read; the line names the files. The delete gate's all-or-nothing stays (it names them too). | jxl_recompressor.py | Fixed |
| 883 | R3-S3 (checked, no change needed): a run that only deletes skipped outputs already met the early djxl/numpy check (its items keep the action `convert`); pinned by a test. | jxl_recompressor.py | Pinned |
| 884 | A-1 (the late review): a TIFF without XMP whose file or folder name held "truncated", "error reading", "empty xmp"… was an error at every run: ExifTool writes the path with `/`, and `.replace(str(path))` took nothing out. `_without_paths` takes every spelling of the command's paths out of a tool's text before it is judged, at every such place; "[minor]" counts only at the start of a message. | jxl_photo_common.py, jxl_tiff_encoder.py, jxl_tiff_decoder.py, jxl_jpeg_transcoder.py | Fixed |
| 885 | R2-rev: a PNG cut inside a metadata chunk ("Corrupted PNG image") was read as a file without marks, and an export so damaged could be written over. "Cannot tell" now. | jxl_photo_common.py | Fixed |
| 886 | R6-S1: `_iccp_refused` took any failed lossless cjxl with "iccp" anywhere in its text (a warning beside a full disk, a file name) for a refused profile, and the page was encoded again without it. Both cjxl lines are asked for, without the paths. | jxl_tiff_encoder.py | Fixed |
| 887 | A-088: a staging folder or `TEMP_DIR` inside the input tree was accepted; what a stopped run left there became a source of the next. Refused at the start (exit 2) in the four backends. | all four, jxl_photo_common.py | Fixed |
| 888 | A-089: `--clean-staging` removed any `<32 hex>_…` older than an hour by its modification date — another program's file, or a copy made now with an old date. Only a real uuid4 prefix, aged by the file's newest date. | jxl_photo_common.py | Fixed |
| 889 | A-097: the sweep of leftover temps removed a temp by its name at once — the decoder removed the recompressor's live in-place temp (2 s old). Only a temp older than `_STAGING_MIN_AGE_SECONDS` by its newest date; a younger one is named in one INFO line. | jxl_photo_common.py | Fixed |
| 890 | A-146: two messages told to rename a temp "before the next run", which removed it. They say when a later run removes it. | jxl_photo_common.py, jxl_recompressor.py | Fixed |
| 891 | R3-S5: an exception other than `OSError` during the move out of staging (a checker that raised, Ctrl+C) left the output under its temp name in the destination folder. Undone for any exception, then raised as it came. | jxl_photo_common.py | Fixed |
| 892 | A-092: a second Ctrl+C that came while a worker was between two tools killed nothing; the worker then started its next tool and the pool waited for it (17 s). After such a press no tool starts (`_STOP_TOOLS`). | all four, jxl_photo_common.py | Fixed |
| 893 | A-055: with djxl 0.11.2 every JPEG recovery without staging failed (`--output_format` only went to 0.12+, and the temp ends in `.tmp`). Passed to every djxl; the command of 0.12+ is unchanged. | jxl_jpeg_transcoder.py | Fixed |
| 894 | A-056: a `checksums.md5` made by `md5sum *` (the line for a `.jxl` is the MD5 of the `.jxl`) made every good recovery `MD5 FAIL (output deleted)` and every archived JPEG a mismatch. Such a line is read as no line, with a warning per file: the recovery is OK, nothing is proven, the archive is kept; an encode skip goes through the adoption by reconstruction (#556). | jxl_jpeg_transcoder.py | Fixed |
| 895 | A-057: `--resize-*`/`--sharpen` on a JPEG/PNG → JXL run (which ignores them) made every file already archived an error "not a derivative". Only the decode direction derives. | jxl_jpeg_transcoder.py | Fixed |
| 896 | The should-fix of R7's review: `_carry_source_boxes` and `reorder_jxl_boxes` rewrote the output in place; a kill in the middle left a cut JXL under its name. Through a temp of the same folder and `os.replace` (a temp no longer than the write path, itself a temp). | jxl_photo_common.py | Fixed |

## Round-105 — exports and lineage: what the transcoder and the recompressor write (2026-11-30)

Round R7 of the fixes of the 2026-11-30 full audit (plan
`261130_Fable_plan_audit-fixes`, findings A-025, A-035–A-040, A-046, A-065,
A-109, A-110; the owner's decisions #19, #23, #24 and #25 (the PNG); #20 is
documentation only). Transcoder, recompressor, the common module, and small
parts of the encoder, the decoder and the wizard. Fixed with
`tests/test_auditfix_r7_export_fidelity.py` (real cjxl/djxl/ExifTool/ImageMagick,
hostile folders with and without `%`), which fails on v2.31.1-dev9 but for its
declared controls.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 864 | A-025: an 8-bit JPEG or PNG with a colour conversion (`--to-srgb`, `--icc-profile`, no resize) was converted from an 8-bit decode in the master's space: a ProPhoto master's sRGB PNG came out up to 23 levels off (three real masters: 19, 20, 23; 0 now against an independent 16-bit conversion). The ImageMagick route decodes a colour conversion at 16 bits too and rounds at the end (the owner's decision #19); the recipe label does not change, so exports already made are not remade. | jxl_jpeg_transcoder.py | Fixed |
| 865 | A-035: a lossy JPEG → JXL lost the IPTC fields its XMP did not hold (`-iptc:all` writes nothing into a JXL); with `--delete-source` they went with the JPEG. The encoder's fill (#640) moved to the common module (`IPTC_TO_XMP_FILL`, `_iptc_fill_args`; the move proven by `tools/move_check.py`) and the convert route runs it when the JPEG has an IPTC record (found in Python: no process for a JPEG without); a name with `%` goes through a small JPEG carrying only the IPTC segments, never the MIE dump. | jxl_jpeg_transcoder.py, jxl_tiff_encoder.py, jxl_photo_common.py | Fixed |
| 866 | A-036: an upright output (a PNG, a JPEG with `--jpeg-orientation upright`, a recompression) of a JXL with a codestream orientation kept the EXIF thumbnail (IFD1) lying down and ExifImageWidth/Height of the stored pixels. `_orientation_reset_args` clears IFD1 and, for the quarter turns, swaps the two sizes in the same copy command; the decoder's TIFF gets the swap (a TIFF has no IFD1 thumbnail); a JPEG turned back to its stored order keeps both, and one made from a recompressed copy, whose EXIF sizes are the upright image's, gets the stored ones (`_stored_size_args`). | jxl_photo_common.py, jxl_jpeg_transcoder.py, jxl_tiff_decoder.py | Fixed |
| 867 | A-037: a lossy JXL written by the transcoder had no encode record: the recompressor re-encoded it with no guard and wrote gen=1. Its History entry ends with the record now; an older one (the transcoder's History entry, its `jxlphoto-src`, no record) counts as one generation of unknown distance for `--on-regeneration`, and the record a recompression writes starts above it (the owner's decision #24). | jxl_jpeg_transcoder.py, jxl_recompressor.py | Fixed |
| 868 | A-038: a derivative of an animated JXL (`--output-icc`, resize, sharpening; the transcoder's colour-converted or resized JPEG/PNG) kept the first frame and said DERIVE OK. Refused per file before anything is written (`_jxl_is_animation`: jxlinfo, else the header read in Python). | jxl_recompressor.py, jxl_jpeg_transcoder.py, jxl_photo_common.py | Fixed |
| 869 | A-039: `--distance` below 0.0001 recorded `cjxl d=1e-05`, which no reader parsed: the generation was missing from the lineage. Written in fixed notation (`_fixed_distance`); the readers take the exponent form of the files already written. | jxl_photo_common.py, jxl_tiff_encoder.py, jxl_recompressor.py | Fixed |
| 870 | A-046: a caption that started a segment with "cjxl d=N e=N …" was cut from `dc:Description`, counted as a generation (the guard stopped the first recompression) and kept the TIFF for ever under `MASTER_MAX_DISTANCE`. A machine block now ends at a segment boundary too; a segment that is only a malformed entry stays "cannot tell". | jxl_photo_common.py, jxl_tiff_encoder.py | Fixed |
| 871 | A-040: `dc:Relation` values read with `-j` and written back changed their text ("1.50" → "1.5", "1e3" → "1000.0", "true" → "True"). The two readers that write them back (the encoder's master, the decoder's TIFF) ask ExifTool for every value quoted (`-api StructFormat=JSONQ`) and keep numbers as text. | jxl_tiff_encoder.py, jxl_tiff_decoder.py, jxl_photo_common.py | Fixed |
| 872 | The owner's decision #23: a recompression kept only the Exif and the XMP; another program's box was gone in silence. The source's other boxes come back byte for byte (`_carry_source_boxes`, the order of `_ordered_box_parts`); `jbrd`, `jhgm`, `jumb` (C2PA) and `jxli` describe the old codestream and are left out with a WARNING each (cjxl copies a JXL input's `jumb` and `jhgm` into its output itself, as `brob` boxes: those copies are taken out of the new file too, `_OLD_BOXES_CJXL_COPIES`); a derivative takes none, with the same WARNING. | jxl_recompressor.py, jxl_photo_common.py | Changed |
| 873 | The owner's decision #25 (the PNG): without `--bit-depth` a PNG follows its master's depth (`jxlphoto-depth`, else the header): 8 bits for an 8-bit master, `PNG_DEFAULT_BIT_DEPTH` for the others; the wizard sends a depth only when one is chosen. An 8-bit PNG still never deletes its JXL (#600). | jxl_jpeg_transcoder.py, jxl_photo.py | Changed |
| 874 | A-065: a PNG derivative's recipe had no depth and a JPEG's no orientation: `--bit-depth 8` over 16-bit derivatives said SKIP. The label records `/b<depth>` (PNG) and `/upright` (an upright JPEG), compared only when both labels carry them, so a label written before never redoes an export. | jxl_jpeg_transcoder.py | Fixed |
| 875 | A-109: a grey master's colour-converted derivative was labelled `sRGB` though a grey image is never converted, its JPEG lost the grey profile, and ImageMagick's PNG carried date chunks (two equal derivatives differed). The label says `grey` (it matches any colour target: no redo loop), the grey profile the master carries is put back, and PNGs are written without `tIME`/`date:*`. | jxl_jpeg_transcoder.py, jxl_photo_common.py | Fixed |
| 876 | A-110: the recompressor's grey derivative with `--output-icc` was labelled with the target too. Labelled `grey`, with the same matching rule. | jxl_recompressor.py | Fixed |

## Round-104 — the TIFF that comes back is the TIFF that went in (2026-11-30)

Round R6 of the fixes of the 2026-11-30 full audit (plan
`261130_Fable_plan_audit-fixes`, findings A-023, A-024, A-026, A-029–A-034,
A-045, A-064, A-107; the owner's decisions #17, #18, #21, #22, #25 (the
decoder's part) and the point P-32). Encoder, decoder and the common module;
the transcoder only reads the shared list of unsafe tags and drops the new
record from its exports. Fixed with `tests/test_auditfix_r6_tiff_fidelity.py`
(real cjxl/djxl/ExifTool, hostile folders, the metadata copies in a folder
with `%` and in one without), which fails on v2.31.1-dev8 but for its
declared controls.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 849 | A-023: a page after the first came back from the decoder without its own IFD tags — resolution 1 × 1 "no unit", no Orientation, PageNumber, WhitePoint, PrimaryChromaticities, X/YPosition — though its JXL carries them (#696). The planning's batch read now asks each page's JXL for that fixed list (the owner's decision #18, by value), each page is written with its resolution and, after the first, the other tags as `extratags`; a page whose tags the read could not read makes the group an error. | jxl_tiff_decoder.py | Fixed |
| 850 | A-024: a TIFF whose resolution had no ResolutionUnit (some Epson scans) came back "per nothing" (tifffile's NONE). A resolution without a unit is written in inches, TIFF 6.0's default. | jxl_tiff_decoder.py | Fixed |
| 851 | A-032: every page of a multi-page TIFF got page 0's XMP packet. A page with its own tag 700 (different from page 0's) gets that packet (`_page_own_xmp`). | jxl_tiff_encoder.py | Fixed |
| 852 | A-029: `-exif:all#` read every IFD of a multi-page TIFF: each master got the ExifIFD of the LAST page and IFD0 tags only other pages had. For a TIFF of more than one page the copy is by group (ExifIFD with its InteropIFD, GPS, the unsafe tags by name) and, when several pages have their own ExifIFD/GPS, each page's through ExifTool's metadata path (`-api SavePath=1`, `TIFF-IFD<n>-ExifIFD`; family 4's copy numbers follow duplicates, not pages: measured), on both routes (`_exif_page_copy_args`, `_exiftool_source(layout=)`). A TIFF of one page is copied as before. | jxl_tiff_encoder.py, jxl_photo_common.py | Fixed |
| 853 | A-034: in a folder with `%`, the MIE container's final IFD0 copy wrote Adobe Camera Raw's IFD0 `OwnerName` (tag 65000) over the camera's ExifIFD `OwnerName`. `_exiftool_source` reads the source's ExifIFD names first and leaves them out of the IFD copy. | jxl_photo_common.py | Fixed |
| 854 | A-031: `InteropIndex`, `InteropVersion` and `CompressedBitsPerPixel` (ExifTool's unsafe tags) never reached a master. One list in the common module (`_EXIF_UNSAFE_TAGS`, the transcoder's #637 names, unchanged there); the encoder names them with `CompressedBitsPerPixel` after its EXIF copy and the decoder gives them back in its one TIFF write. | jxl_tiff_encoder.py, jxl_tiff_decoder.py, jxl_photo_common.py | Fixed |
| 855 | A-033: `--matrix` pasted the original ICC over pixels djxl 0.13 had not converted to linear Rec.2020 (it was believed to ignore `--color_space` for a lossless master; it converts, but names the old profile, checked again on 2026-12-22): about a stop darker, OK. The profile djxl writes must be linear Rec.2020 (`_is_linear_rec2020_profile`) or the page is an error; `apply_icc_transform` raises instead of returning the pixels unconverted. | jxl_tiff_decoder.py | Fixed |
| 856 | P-32 (the owner's call): `--target-icc` without `--matrix` was a warning and the run decoded without the profile asked for. Now a usage error, exit 2; the wizard's option requires `matrix`. | jxl_tiff_decoder.py, jxl_photo.py | Fixed |
| 857 | A-045: a MINISBLACK page with 3 or 4 samples was archived as an "RGB" master with no mark. Refused (with an RGB page of 1 or 2 samples): an error for the file, no JXL. | jxl_tiff_encoder.py | Fixed |
| 858 | A-064: a lossless encode whose ICC profile the PNG reader refused (cut, CMYK or Lab on RGB) never became a master. Encoded once more without the iCCP (`_iccp_refused`), the profile in XMP only, a WARNING; `_png_without_colour_chunks` moved to the common module (the recompressor's copy). | jxl_tiff_encoder.py, jxl_photo_common.py, jxl_recompressor.py | Fixed |
| 859 | A-107: a master of v2.18 or older whose CreatorTool held only the ICC decoded into a TIFF whose CreatorTool said `jxl_tiff_decoder`. The tag is removed instead. | jxl_tiff_decoder.py | Fixed |
| 860 | The owner's decision #25 (the decoder's part): `DEPTH_POLICY` defaults to `preserve_original` (every page at the depth it had), and the wizard's fallback with it. | jxl_tiff_decoder.py, jxl_photo.py | Changed |
| 861 | A-030: an IPTC block over 4 KB (or one living only in a Photoshop block over 4 KB) was not carried, the fields outside `IPTC_TO_XMP_FILL` were lost and the log said the IPTC was kept. The IIM rides whole as the 33723 token whatever its size (the owner's decision #21); the Photoshop block keeps its limit and the end-of-run line is a WARNING that says the IPTC travels apart. | jxl_tiff_encoder.py | Fixed |
| 862 | The owner's decision #22: private TIFF tags of a numeric type (SHORT … DOUBLE, LONG8) were dropped without a line. Carried as `jxlphoto-tifftag:<code>:<type>:<hex>:<II\|MM>` under the size rule of the byte tags; a pointer (types 13/18, `_PRIVATE_TAG_POINTERS`) never, with an INFO line; the decoder writes the values back in its TIFF's byte order (a LONG8 is left out of a classic TIFF, with a warning). | jxl_tiff_encoder.py, jxl_tiff_decoder.py | Fixed |
| 863 | A-026: a Capture One export's preview page, which the encoder leaves out, was not recorded: the TIFF came back with one page less (photo-backup's restore too, exit 0). The main page's JXL records each page left out (`jxlphoto-droppedpage`, the owner's decision #17) and the decoder rebuilds it from the main image at its place (`_rebuild_dropped_pages`), converted to sRGB without a profile as Capture One's own is (the review: the main image's ProPhoto numbers untagged came out flat); photo-backup's contract accepted the two answers first (PB-1). | jxl_tiff_encoder.py, jxl_tiff_decoder.py, jxl_jpeg_transcoder.py, jxl_photo_common.py | Fixed |

## Round-103 — the wizard says and sends what the script does (2026-11-30)

Round R5 of the fixes of the 2026-11-30 full audit (plan
`261130_Fable_plan_audit-fixes`, findings A-002, A-021, A-027, A-049, A-052,
A-053, A-054, A-061–A-063, A-068–A-079, A-081, A-099–A-101, A-105, A-106,
A-121, A-123, A-126; the owner's decisions #8 (the wizard's side), #9, #26,
#27 and the manifest decision; the points P-20, P-23–P-26; the should-fix S6
of the R3 review and S2 of the R4 review). All in the wizard
(`jxl_photo.py`) but #846 (the transcoder's plan). Fixed with
`tests/test_auditfix_r5_wizard.py` (ScriptedUI, the config in tmp_path,
hostile folders; the A-051 twin with a real cjxl), which fails on
v2.31.1-dev7 but for its declared controls.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 813 | A-002, the owner's decision #8: an adoption without the scan (`--no-adopt-scan`, answered in `[D]` for ONE run) was saved in `last_adopt_scan` and the last job's options, so every "Repeat last job" and preset adopted without proof, with `--delete-skipped`, and the panel said only "Delete source: ON". It is never saved (not in `last_*`, a preset, a task's memory); a session or preset that still carries it is replayed WITH the scan, and the panel says so, with "Delete already-converted: ON" and the provenance check. | jxl_photo.py | Fixed |
| 814 | A-021: a saved job's conversion type was checked alone: a JPEG → JXL preset holding `jxl_recompress` built no conversion flag and ran the transcoder in its pure auto mode (both directions) with `--delete-source`. `_session_number_error` checks it against the tasks of the saved direction (refused, never defaulted, #319(e)); `_policy_conversion` fails closed, and the gate `conversion_known` refuses such a job before anything. | jxl_photo.py | Fixed |
| 815 | A-027: a word without `--` in the expert flags became the child's OUTPUT folder (a mode-0 job wrote its masters into `<the wizard's folder>\<word>`, rc 0) or made a mode-2 child exit 2 after the HHMM ("WRAPPER bug"). `_expert_flags_problem` refuses any such word (`_stray_words`: the probe's `output` or a positional extra), and `_child_flags`/`_flags_set_options` read nothing from such flags. | jxl_photo.py | Fixed |
| 816 | A-049: the review of a JXL → JXL job in place said "Delete the sources: no". The row and the summary say "REPLACES each source JXL in place (originals NOT kept)" when `_jxl_run_replaces_in_place` says so. | jxl_photo.py | Fixed |
| 817 | A-052, the owner's decision #26: the wizard sent its own 7 / 95 / 0.1 (`ToolConfig.default_*`): `CJXL_EFFORT`, `JPEG_DEFAULT_QUALITY` and `CJXL_DISTANCE` edited in a script or the overlay never reached a wizard job. The three settings are None = the script's (written to the file only when chosen; a stored 7 / 95 / 0.1 reads as not chosen, 0.05 stays); a new job, the review, the quality step and menu 9 → 1 read the child; a task's memory forgets a value equal to the script's (`_script_own_fields`). | jxl_photo.py | Fixed |
| 818 | A-053: Auto Mode recommended mode 1 for a folder whose only subfolder held the files; mode 1 converted nothing and said "Conversion completed successfully!". Mode 1 is recommended only with files in the folder itself (else mode 3), the preview of modes 0/1 counts the folder's own files, and a run with no file of its kind in scope says "Nothing to convert". | jxl_photo.py | Fixed |
| 819 | A-054: Settings → 1 saved the staging folder with the quotes of "Copy as path"; every later job exited 2 ("WRAPPER bug"). The staging question goes through `_ask_folder` (quotes out, `%VAR%` and `~` expanded, checked before it is saved); the marker loses a paste's quotes. | jxl_photo.py | Fixed |
| 820 | A-061: the "Delete already-converted originals anyway?" of a lossy direction was not asked when the delete came from the expert flags. It is asked for a delete of the flags or of the script too; a "no" there refuses the job (the flag cannot be taken out of the command). | jxl_photo.py | Fixed |
| 821 | A-062, the owner's decision #9: `DELETE_SOURCE = True` at the top of a script was never read by the wizard: the job deleted with no HHMM and the review said it did not. `_job_deletes` includes it (`_script_deletes`); the HHMM, the review ("set in the script"), the replay panel, the unattended preset refusal and the command line (`--delete-source --delete-confirm-off`, its `DELETE_SKIPPED` as `--delete-skipped`) treat it like `[D]`. | jxl_photo.py | Fixed |
| 822 | A-063: the options screen offered `ask` for the recompressor's four policies; under the wizard the child cannot ask, and every such file was skipped without a word. Not offered; a saved job with `ask` is refused with the reason. | jxl_photo.py | Fixed |
| 823 | A-068: `--flag="value"` in the expert flags kept the quotes in the value (a marker `"_EXPORT"` matched nothing: 0 files, rc 0) and a space inside them split it in two. `_split_expert_flags` takes the quotes out where a value starts (a token's start, right after an option's `=`) and keeps the spaces inside. | jxl_photo.py | Fixed |
| 824 | A-069: an empty value given on the command line (`--export-subfolder ""`) changed the run (every subfolder) but not the plan the wizard counted and checked collisions with (`_with_child_marker` set only truthy values). `is not None`, as the children read the flags. | jxl_photo.py | Fixed |
| 825 | A-070: a free-text value of the options screen (`0,5`) reached the child, which exited 2 after the HHMM. The screen checks a typed value with the review's own checks and the child's parser; a new gate (`child_argv_parse`, path `common`) parses the job's whole command line with the child's parser before the HHMM and refuses with the child's words. | jxl_photo.py | Fixed |
| 826 | A-071: `--repair-jbrd`, `--refresh-explorer-thumbnails`, `--restamp-moved` and `--clear-icc-cache` typed in the expert flags of a conversion passed every gate, without the menu's dry run, and stayed in the preset. Refused, naming the menu. | jxl_photo.py | Fixed |
| 827 | A-072 (P-20): a settings file that did not parse as JSON — even a valid one saved with a BOM — was replaced by the defaults at the next save, every preset lost. Read with `utf-8-sig`; one that cannot be read is moved to `<file>.corrupt-<date>-<time>` first, and the warning names it. | jxl_photo.py | Fixed |
| 828 | A-073 (P-20): two wizard windows: the save of one wiped the preset the other had just saved. Every save reads the file again and applies only this window's changes to the presets and the task memories (`_merge_keyed`). | jxl_photo.py | Fixed |
| 829 | A-074: the folder exclusion was the last job's of any task: an "Archive TIFFs" exclusion was the Enter of the next "Restore TIFFs". Read from the task's own memory. | jxl_photo.py | Fixed |
| 830 | A-075: the mode-7 subfolder a manifest derived from its Sources was written into the job's `mode_config`; after `[d]` then `[r]`/`[s]` it was saved, and a later row with another subfolder converted nothing. A run key (`_manifest_derived_subfolder`) read by `_row_effective_options`. | jxl_photo.py | Fixed |
| 831 | A-076, the owner's manifest decision: a row whose child exited 2 stopped the whole manifest with "This is a WRAPPER bug … same flags". It is that row's error and the rows after it run (only -1 and 130 stop); the two known cases are refused before the first row (the folder-name check for `jxl2jpeg`/`jxl2png` rows too; a `jxl2jxl` mode-2 row whose Destination is its Source, `_gate_manifest_mode2_onto_source`); an unattended manifest with a failed row ends with exit 1. | jxl_photo.py | Fixed |
| 832 | A-077: a manifest with a `RenameFrom` column and no `RenameTo` column renamed to nothing instead of the run's value. Refused when it is read (and the reverse). | jxl_photo.py | Fixed |
| 833 | A-078 (P-26): "Reset all settings" asked about "settings" and erased the presets and every task's memory too, with no copy. It says how many presets go and copies the file to `<config>.bak` first (`reset_settings_flow`). | jxl_photo.py | Fixed |
| 834 | A-079 (P-25): Auto Mode recommended mode 0 "by default" — for JXL → JXL that replaces the sources, with the text "files stay side by side"; a flat folder (no subfolder) fell to "No clear structure". `has_flat_structure` is computed for every folder; JXL → JXL is never recommended an in-place mode, and the text of modes 0/8 is the mode step's own (`_mode_0_8_text`). | jxl_photo.py | Fixed |
| 835 | A-081: the preview and the generated manifest of modes 4/5 named the shipped folders (`JXL_16bits`, `TIFF_16bits`, `JPEG_recovered`, `JXL_jpeg`, `JXL_small`) whatever the scripts' settings said. Read from the child (`_mode45_names`). | jxl_photo.py | Fixed |
| 836 | A-099: the wizard's own "Also delete skipped sources" alone counted for the conflicts (`--restamp-then-sync` refused), while the same flag typed alone was inert. Inert too. | jxl_photo.py | Fixed |
| 837 | A-100: a derivative set at the top of the recompressor (`OUTPUT_ICC`, `RESIZE_MODE`, `SHARPEN`) was unknown to the wizard: an in-place or deleting job charged the HHMM and the child exited 2. Counted as a derivative (`_script_derivative`; the transcoder's decode too). | jxl_photo.py | Fixed |
| 838 | A-101: a manifest column named twice (the second won), or a value in a column with no header, was ignored without a word. Refused when the manifest is read. | jxl_photo.py | Fixed |
| 839 | A-105: every manifest row of mode 1/3–8 sent its Destination (= Source) as the output positional, and every child logged a WARNING that it ignores it — one per row in the owner's nightly presets. Sent only in modes 0/2 or when it differs from the Source. | jxl_photo.py | Fixed |
| 840 | A-106: a TIFF → JXL manifest with `[D]` did not show the `MASTER_MAX_DISTANCE` note before the HHMM, as a direct run does. | jxl_photo.py | Fixed |
| 841 | A-121: a preset of a newer format (schema > 2) was replayed from its `last_*` copy without a word. Warned. | jxl_photo.py | Fixed |
| 842 | A-123: Auto Mode's preview of modes 6/7 showed the export folder (or the mode-7 subfolder) as the destination. It shows `<marker>\<the script's export folder>`. | jxl_photo.py | Fixed |
| 843 | A-126: menus 5/6/7 and the folder of a new job did not expand `~` or `%VAR%`, and menu 6 checked its folder only after three more questions. One `_ask_folder` (with `_folder_text`/`_folder_problem`) for every folder question, checked first. | jxl_photo.py | Fixed |
| 844 | The owner's decision #27: the HHMM said "Original files will be DELETED" for every task. It names what the task deletes and when (`_hhmm_delete_text`; a transcoder run in pure auto says it runs both directions); the qid `gate.hhmm` is unchanged. | jxl_photo.py | Fixed |
| 845 | R3-S6: since 2.31.1-dev6 the recompressor checks the pixels of every deleting or in-place run by itself (`VERIFY_ROUNDTRIP`), and `[D]` of a JXL → JXL job still asked whether to verify — an answer that changed nothing. Said instead of asked while the script's setting is on (the command line unchanged); the review shows "Pixel check before delete/replace: on (set in the script)". With the setting off the question is back. | jxl_photo.py | Fixed |
| 846 | R4-S2: an auto run's JPEG archive whose JPEG is already there as `foto.jpeg` writes to that name (A-051), but the transcoder's plan (`_planned_pairs`) still said `foto.jpg`: the wizard's count showed a file the run skips. The plan names the twin (`_auto_twin_output`; by name and jbrd box when it reads no marker). | jxl_jpeg_transcoder.py | Fixed |
| 847 | P-23: a manifest with mode-8 rows asked "Manifest contains DELETE-mode (8) entries"; mode 8 is a layout and deletes nothing. The question says what the modes do. | jxl_photo.py | Fixed |
| 848 | P-24: menu 6 (Explorer thumbnails, which edits files in place) ran for real by default; a dry run is the default, as in menus 5 and 7. | jxl_photo.py | Fixed |

## Round-102 — only a faithful copy proves an archive; a file of another origin is not written over (2026-11-30)

Round R4 of the fixes of the 2026-11-30 full audit (plan
`261130_Fable_plan_audit-fixes`, findings A-001, A-003, A-005, A-006, A-010,
A-020, A-050, A-051, A-059, the owner's decisions #5, #6, #8 and #10, and the
should-fix S2 of the R3 review). Rare cases all: an expert flag over an
unusual library (`--provenance adopt` over a JPEG archive), a reduced decode
followed later by `--delete-skipped`, an export put back beside the JXL it
came from, a JPEG with the wrong extension, an output folder inside the
input. Fixed with `tests/test_auditfix_r4_not_a_copy.py` and
`tests/test_auditfix_r4_gate_pool.py` (real codecs and ExifTool, hostile
folders), which fail on v2.31.1-dev6 but for their declared controls; the
first also pins A-142 (T19 of F5-5: `_lossy_skip_unproven`, which had no
test — the mutation dies against it). Three older mocked tests of the
decoder's gate stub the new reduced-decode check as they stub the pixel
record (their TIFFs are not real files); one gain-map test gives its "PNG
source" PNG bytes (a source is now read, not named).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 799 | A-001: `--provenance adopt` (with the scan and with `--no-adopt-scan`) took a lossless JPEG archive (jbrd) at the output's name for the TIFF's master: the stamp wrote XMP into the container (djxl no longer rebuilt the JPEG) and the gate deleted the 16-bit TIFF behind an 8-bit copy made from a JPEG. A jbrd output, or one whose box cannot be read, is refused by both adopt branches (also on a dry run), `_rewrite_master_relation` refuses to write into one (the restamp's last defence too), `_skipped_archive_proof` never takes one as proof (the decoder's #745 rule), and `_jxl_is_lossless` is None for one ("JPEG bitstream reconstruction data"). | jxl_tiff_encoder.py | Fixed |
| 800 | The owner's decision #8: an output adopted in the same run was compared by the delete gate like any skipped output — at 20 dB for a lossy one. The outputs this run stamped (`_ADOPTED_OUTPUTS`, run state, in `_SERVE_FILE_CACHES`) are compared as the adopt scan compares them (`_gate_check_args`: lossless = pixel-identical, else this run's distance) at `ADOPT_MIN_PSNR`, with or without `--no-adopt-scan`. | jxl_tiff_encoder.py | Fixed |
| 801 | A-003: a TIFF decoded at `--depth 8`, through `--matrix` (and `--target-icc`), with `--basic` replacing the master's profile, or converted from a lossy ICC blob of an A2B-only profile carried the same `src`/`srcsum`/`pixsum` as a faithful decode; the run that wrote it kept the JXL, but a later `--delete-skipped` deleted the master behind it. The decoder writes `jxlphoto-reduced:<what>` (depth8, matrix, basic, a2b, target-icc) with the other XMP edits (`copy_metadata(reduced=)`, a new last parameter; `_mark_reduced`); the `--delete-skipped` gate and its dry-run preview keep the JXL behind such a TIFF, and behind one written before the token whose page is shallower than the JXL's `jxlphoto-depth`, whose profile is A2B-only over a lossy ICC blob (read from the codestream header in Python: `_header_lossy_icc_blob`, common), or whose embedded profile is not (or is missing where) the one the JXL carries in XMP (`_skipped_tiff_reduced`); a read that fails keeps it. The encoder never carries the token into a master. | jxl_tiff_decoder.py, jxl_photo_common.py, jxl_tiff_encoder.py | Fixed |
| 802 | The owner's decision #6: the strict "original master" refusal existed only in the collapsing modes; elsewhere `--overwrite --delete-source` replaced an original TIFF (no `jxlphoto-src` of its own) by the decode and deleted the JXL. In a run that deletes, such a TIFF — or one whose marks cannot be read — is `"refused"` in every mode, even with `--overwrite`, never `"skipped"`; without a delete `--overwrite` is as documented. | jxl_tiff_decoder.py | Fixed |
| 803 | A-059: `--overwrite` replaced a decode retouched since without a word (the transcoder says it for its exports since dev2). The decoder says `replaced an edited TIFF: <name>` per file and `Edited TIFFs replaced (N):` at the end (WARNING, never ERROR); a TIFF without a pixel record says nothing; a record that cannot be checked is said once. The recap is one helper in common (`_log_edited_replaced(g, what)`, the transcoder's moved there). | jxl_tiff_decoder.py, jxl_photo_common.py, jxl_jpeg_transcoder.py | Fixed |
| 804 | A-005: a JXL without the toolkit's mark (another program's, a derivative, an older master) was replaced by the JPEG or PNG exported from it (`--force-transcode`, `--force-convert`, auto with `--sync`/`--overwrite`), and the gate deleted the export. In `_foreign_overwrite_filter` (`lossless_route=`, a new last parameter of it and of `_provenance_filter`): the lossless route never writes over a `.jxl` without a jbrd box; the convert route replaces one without `jxlphoto-src` only with `--overwrite` typed, and never when the source's own `jxlphoto-src` names it (`_image_xmp_mentions`); cmd_auto's collision abort sees the JXLs a deleting run leaves untouched (`_auto_sources(untouched=)`, a new last parameter). | jxl_jpeg_transcoder.py | Fixed |
| 805 | A-006: the overwrite guard judged an existing `.jxl` by its XMP marker before asking whether it is a jbrd archive: a v2.0.0–2.0.3 archive (markers of its day) was written over by its JPEG edited since; an export's archive was refused as "another source" with `--overwrite`. The jbrd box is asked first (an archive by its checksum line or reconstruction, a box that cannot be read refused); the JXL → JPEG recovery is judged by its checksum before any marker, as in the strict filter. | jxl_jpeg_transcoder.py | Fixed |
| 806 | The owner's decision #10: `_lineless_archive_refusal` refused only on positive evidence, so a lineless archive whose reconstruction could not run (djxl < 0.12, a timeout, a damaged archive) was written over. That is a refusal now ("could not rebuild the archive to compare"); a dry run runs none and refuses none. | jxl_jpeg_transcoder.py | Fixed |
| 807 | A-020: the keep reasons for a JPEG source (HDR gain map, Motion Photo / data after the picture), the reconstruction gate and `encode_to_jxl`'s `is_jpeg_input` were decided by the file's extension: an Ultra HDR JPEG named `.png` was re-encoded lossy and deleted, its gain map with it, and at d=0 it missed `_jpeg_archive_flags`. The content decides (`_is_jpeg_file`, FF D8); a source that cannot be read is kept. | jxl_jpeg_transcoder.py | Fixed |
| 808 | The owner's decision #5: a JXL → 16-bit PNG with `--delete-source` deleted a master that is one page of a split multi-page TIFF, or one whose extra channel is a scanner's infrared (a PNG calls it alpha). `_lossy_decode_keep_reason` keeps both (`_split_page_tokens`, common; `jxlphoto-extrasamples:0`), from the read #734 already makes; a read that fails keeps it. | jxl_jpeg_transcoder.py, jxl_photo_common.py | Fixed |
| 809 | A-050: auto mode run again over its own output decoded the JXL it had just made of a PNG into a lossy JPEG nobody asked for (and aborted from the third run on); in mode 3 it decoded every archive it had just written. A JXL whose `jxlphoto-src` names a JPEG/PNG of the run is set aside (`_jxls_made_from_run_sources`, one batch, only the JXLs whose stem a source shares); mode 3 leaves out the JXLs in its own `CONVERTED_JXL_FOLDER` folders below the input root while it encodes (the owner's P-05); a decode asked for by hand is unchanged. | jxl_jpeg_transcoder.py | Fixed |
| 810 | A-051: auto mode over `photo.jpeg` wrote `photo.jpg` (the recovery's name) on the second run and aborted on the duplicate from the third. The archive pair is matched by stem across the JPEG extensions, proven by content (`_archive_of`); the recovery takes the name of the JPEG already there (`_existing_jpeg_twin`, `_AUTO_OUTPUT_OVERRIDE`, run state). | jxl_jpeg_transcoder.py | Fixed |
| 811 | A-010: the recompressor in mode 2 with the output folder inside the input tree overwrote a source of the same run that the policy skipped (`--on-unknown skip`) with the re-encode of another source of the same name. An item that writes, not in place, whose destination is another source of the run aborts the run before any write (`_abort_on_output_over_a_source`, exit 2, naming both). | jxl_recompressor.py | Fixed |
| 812 | R3-S2: since R3 the recompressor's gate checked the pixels of every output already there (`--delete-skipped`) one at a time — 1.65 s per 45 MP file. The cheap gates of pass 1 are one function (`_gate_cheap_checks`), and the checks of the items they pass run in a pool of the run's memory-capped worker count, read in order where pass 1 called them (`_delete_gate(workers=)`, a new last parameter). See the measurement in `docs/performance_details.md`. | jxl_recompressor.py | Fixed |

## Round-101 — the file a gate judged, checked again before it acts (2026-11-30)

Round R3 of the fixes of the 2026-11-30 full audit (plan
`261130_Fable_plan_audit-fixes`, findings A-014 … A-019, A-085, A-086, the
owner's decisions #1, #2, #3, #12 — with its complement of 30/11, the
`VERIFY_STAGING_COPY` setting — and #16). The rule of the round: the
identity of the file a gate judged is kept from the judgement and checked
again right before the unlink or the swap. Rare cases all: a file saved over
or re-exported during a run, two runs on one output, a copy to another drive
that damages bytes without an error, an ExifTool failure, a `checksums.md5`
held by another program. Fixed with
`tests/test_auditfix_r3_recheck_before_acting.py` (real codecs and ExifTool,
hostile folders), which fails on v2.31.1-dev5; the same file pins three
guards no test had (the audit's A-159/D12, the decoder's "never left
staging", at the gate itself; A-160/T08, the transcoder's "source changed
since read"; A-161/R01, the recompressor's unread group markers) — the three
mutations of F5-5 die against it. Older tests whose fixtures were pure noise
(below the 20 dB floor once a deleting or in-place recompression checks its
pixels) got photo-like fixtures, and the tests that broke the move out of
staging through `shutil.move` break its new steps (`os.rename`, then
`shutil.copy2`).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 788 | A-014: the recompressor's delete gate asked "did the source change?" in its first pass and deleted in its third without asking again — after every other file's checks (a round-trip decode each with `--delete-skipped`): a source rewritten in between was deleted, its new version never read. Pass 3 now asks again right before each unlink, the source as this run read it and the output as this run wrote it (`_changed_now`: `_source_changed_since_read`, `_changed_since_promoted`); a multi-page document's pages are all asked before its first unlink, and one that changed keeps the group. | jxl_recompressor.py | Fixed |
| 789 | A-015: the decoder's gate checked that the final TIFF exists, is whole and is on the disk, never that it is still the TIFF this run wrote: one saved over between the move and the gate (a crop, another run's output) certified the deletion of the JXL. The (size, mtime_ns) of each TIFF is kept right after the local swap or the move out of staging (`_note_written`, `_written_outputs`, cleared per run and in `_SERVE_FILE_CACHES`) and checked right before the delete (`_changed_since_written`): a TIFF that changed keeps its group. | jxl_tiff_decoder.py | Fixed |
| 790 | A-016: `--provenance adopt` compared the TIFF with its unmarked archive at planning, then stamped the `srcsum` of the TIFF as it was AFTER the confirmation: a TIFF changed meanwhile (its date kept) was stamped as archived, never compared, and deleted. The adopt check keeps the TIFF's stat and content id BEFORE it judges the pair; the stamp writes that id (`_provenance_marker_args(srcsum=)`, a new last parameter) and is skipped, with a WARNING, when the TIFF changed since (`_changed_since`) — the gate then keeps the TIFF. Both routes (with the scan and `--no-adopt-scan`). | jxl_tiff_encoder.py, jxl_photo_common.py | Fixed |
| 791 | A-017: the transcoder judged an existing archive against its JPEG at planning only (the checksum line), and the worker decided by date: a JPEG edited during the run, before its turn, was archived over the archive of its previous version. The state of every JPEG/PNG source whose output exists is kept at planning (`_record_source_ids_at_planning`, `_planned_source_ids`, cleared per run and in `_SERVE_FILE_CACHES`) and checked right before an existing output is replaced (`_refuse_if_source_changed` in `encode_one_transcode` and `encode_to_jxl`; the staging movers): such a file is refused, an error of the run, the archive untouched; the next run judges the new version. The gate's line for a source changed since it was read no longer says "its current version was never archived". | jxl_jpeg_transcoder.py | Fixed |
| 792 | A-018: the move out of staging checked the final name before the copy (#615) and ended with `os.replace`: a file another run wrote there during a copy to another drive was replaced. `_promote_from_staging` takes the caller's checker (`changed=`, a new last parameter: the encoder, the transcoder and the recompressor pass `_output_changed_since_planned`, the decoder `_judged_change_reason`) and asks it again after the copy; the final step is `_rename_into_place` (the rule of `_swap_into_place`, now one copy for both): an output that was not there when the move began is renamed in without replacing. Any refusal undoes the move (the temp renamed back into staging, or the copy removed) — MOVE FAILED, kept in staging — and the staged file is removed only once the final name holds the output. | jxl_photo_common.py, the four backends | Fixed |
| 793 | A-019 and the owner's decision #12: whether a move out of staging is a copy was decided by the volumes' serial numbers (`_same_volume`), which say "one volume" for a share of the same disk (`\\localhost\C$`) where a rename fails — the copy went uncompared even in a run that deletes (#749 reopened). The rename now decides: `os.rename` first, and when it fails, `shutil.copy2` compared with the staged file (size + MD5) — in a run that deletes always, in any other run unless the new setting `VERIFY_STAGING_COPY` (True, at the top of the four backends, in the overlay — not a safety setting: the owner can turn it off from menu 9) is off. `_same_volume` is gone. | jxl_photo_common.py, the four backends | Fixed |
| 794 | A-085 and the owner's decision #2: in place, group markers that could not be read were read as "no group" (a fail open written in the docstring): a page that failed left its siblings replaced, one document in two generations. `_hold_incomplete_in_place_groups` now makes every runnable in-place item `skip_unread` (an error of the file, not replaced) when the read is incomplete, and `process_group` holds every in-place item when its own read fails. | jxl_recompressor.py | Fixed |
| 795 | A-086: `--repair-jbrd` replaced the file first and wrote its `checksums.md5` lines after: with the db held by another program, the repaired file kept the OLD JPEG's line, every later audit said `REBUILDS ANOTHER JPEG` and no run could fix it. The lines (the rebuilt JPEG's MD5, the copy's self-hash) are written before the swap; a line that cannot be written leaves the file as it was (`STILL BROKEN`, repaired by the next run). The EXIF-layout fix writes its self-hash line before its swap too, and says it is only the self-hash. | jxl_jpeg_transcoder.py | Fixed |
| 796 | The owner's decision #1: the recompressor's `VERIFY_ROUNDTRIP` (False) checked only with `--verify-roundtrip`, so an in-place recompression or a deleting one replaced or deleted a source on structural checks alone. It is now True and means what the encoder's does — the gate's switch (`_verify_wanted`): a run that deletes its sources and every file replaced in place decode the re-encode and compare it with the source first; a plain copy to another folder is not checked, a derivative never; `--verify-roundtrip` (`_VERIFY_TYPED`) checks every re-encode. The memory budget reads the effective rule (`_VERIFY_IN_RUN`), and a run that checks without djxl, numpy or imagecodecs exits 2 before any file. Still a safety setting (not in the overlay). | jxl_recompressor.py | Fixed |
| 797 | The owner's decision #3: the recompressor's gate refusal of a whole run ("Group markers could not be read … NOTHING will be deleted") was an ERROR line in a run that ended with 0 and 0 errors. `_delete_gate` returns its failures; the run counts them (exit 1, the JSON summary's `errors`). A per-file KEEP is not an error. The other three backends have no gate that gives up a whole run. | jxl_recompressor.py | Fixed |
| 798 | The owner's decision #16: the Ctrl+C line said "no source is deleted" while an in-place replacement in progress completes its swap (by design: a file half swapped is worse). The line (and the recompressor's page, `AGENTS.md`) now say that no new file starts and nothing is deleted from then on, and that the files in progress finish, an in-place swap included. No change in behaviour. | jxl_photo_common.py | Fixed |

## Round-100 — an XMP ExifTool could not parse read as "no tag" (2026-11-30)

Round R2 of the fixes of the 2026-11-30 full audit (plan
`261130_Fable_plan_audit-fixes`, findings A-011, A-012, A-044, A-047, A-048,
A-087, A-090, A-093, the owner's decision #11: "one helper; error and
keep"). ExifTool answers a file whose XMP packet it cannot parse with exit 0
and the XMP tags missing; with a list of tags, its warning reaches the JSON
only when `-Warning` is asked, and stderr only when none of the tags asked
was found. One helper, `_exiftool_unreadable` (common), now names such an
answer for every reader, and a "cannot tell" is never cached. Rare cases
all: one damaged byte in a packet, a packet cut short, a temp disk full
during the ICC test, a version probe that timed out under load. Fixed with
`tests/test_auditfix_r2_exiftool_unreadable.py` (real codecs and ExifTool,
hostile folders), which fails on v2.31.1-dev4, plus a case each in
`tests/test_exiftool_stay_open.py` and `tests/test_planning_stubs.py`.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 780 | A-011: the provenance batch (`_read_source_markers_batch`) asked only `-XMP-dc:Relation`; a master whose XMP ExifTool could not parse came back "answered, no marker", and with `--overwrite` every backend's guard let a run write over what was another photo's only copy. The batch engine (`_exiftool_batch`) now asks `-G4 -Warning -Error` in every head (`-G4`: every warning of the file — `-Warning` alone gives the first, and a harmless EXIF one such as "Invalid PrintIM header" hid the XMP's; `_plain_entry` gives the plain tag names back) and reduces an entry that is not an answer (`_batch_entry_unreadable`: an Error, or a warning `_exiftool_unreadable` knows) to its SourceFile and an Error: the file is `unread`, refused. A stub that warns sends its chunk to the files (#676's rule; measured: a stub warns exactly when its file does). | jxl_photo_common.py, the four backends | Fixed |
| 781 | A-012: `_source_tags` raised only on an empty answer: the same XMP read as "no token", and a JXL → 16-bit PNG run with `--delete-source` deleted the master the #734/#691 gates keep; a JPEG export came out "OK" without its XMP. It now asks `-G4 -Warning` too (on stderr the warning comes only when no tag asked was found — with the EXIF resolution there, never) and raises on a non-zero exit or such a warning, caching nothing. The recompressor's orientation-marker read no longer swallows the failure. | jxl_photo_common.py, jxl_recompressor.py | Fixed |
| 782 | A-044: `-XMP<=FILE` with a block ExifTool opens and refuses ("Invalid XMP data for XMP:XMP") answers exit 0 and writes nothing: a TIFF whose XMP packet was cut short gave a master "OK" without any of it, and `--delete-source` deleted the TIFF. `_unread_source_failed` makes that a failed command, like "Error opening file" (#686). A packet the extraction itself cannot parse ("XMP format error", then "Nothing to write") is not "no XMP" either (`extract_xmp_original`). | jxl_photo_common.py, jxl_tiff_encoder.py | Fixed |
| 783 | A-047: the cautious ICC test read any error exit of cjxl, twice, as "cjxl refuses this profile" and cached "skip": a cjxl that could not WRITE its test file (a full temp disk) made every later lossy master of that profile carry sRGB in its codestream. The exit is a verdict now only when the same command on the image without the profile works; else "cannot tell" (nothing cached). The test folder is made in `TEMP_DIR`, and the cache's generation is `t=4`. | jxl_tiff_encoder.py | Fixed |
| 784 | A-048: the encoder's reads of the TIFF's extracted XMP (`read_existing_relation`, `read_existing_description`, `read_existing_creator_tool`) answered `[]` / `""` when the read failed (a kept-open ExifTool that died mid-batch answers -1): the user's dc:Relation values were cleared, reported OK. They raise now on a non-zero exit or an unparsed XMP; `extract_xmp_original` says "no XMP" only when ExifTool answered that. | jxl_tiff_encoder.py | Fixed |
| 785 | A-087: the decoder's multipage reader left a file with no entry in the batch's answer (or one that came back under another path) standalone, outside `_mpg_marker_failures`: its page could be decoded and deleted alone, the group left incomplete. Only a clean entry is an answer now; the rest go to the failures and the delete gate keeps their group. | jxl_tiff_decoder.py | Fixed |
| 786 | A-090: the other readers had A-011's hole — the recompressor's encode record ("no record" → ON_UNKNOWN instead of #690's `skip_unread`), page groups and page counts (complete), the derived label (`None`, "not a derivative"), the decoder's profile preview, the origin read (`_read_origin_inputs`, a clean input). Each now writes its own "cannot tell" for an entry that is not an answer; the recompressor's two group readers also for a file with no entry. | jxl_photo_common.py, jxl_recompressor.py, jxl_tiff_decoder.py | Fixed |
| 787 | A-093: `_tool_version` was an `lru_cache` that kept a probe's `None`: one probe that timed out under load left every later job of a `--serve` process without the libjxl 0.13 flags (#669, #670). Only a version found is remembered now; an unknown one is probed again at the next call. | jxl_photo_common.py | Fixed |

## Round-99 — a file that could not be read was taken for one without a record (2026-11-30)

Round R1 of the fixes of the 2026-11-30 full audit (plan
`261130_Fable_plan_audit-fixes`, findings A-004 … A-149, the owner's
decisions #4 and #7). The rule of the round: a read that failed answers
"cannot tell", and at a gate "cannot tell" is keep / refuse / the file's
error — never "not a JPEG archive", "no record" or "OK". Rare cases all: a
file held by another program for an instant, a missing or failing jxlinfo, a
TIFF decoded before v2.8.1, an export retouched in an editor that moves the
XMP, a disk full during a copy. Fixed with `tests/test_auditfix_r1_cannot_tell_files_a.py`
and `_b.py` (real codecs, hostile folders), which fail on v2.31.1-dev3; the
same files pin two guards no test had (the audit's A-158, the decoder's
unreadable jbrd box, mutation D08; A-143, the recompressor's verbatim-copy
check, mutation R15), and a static test refuses a new `has_jbrd_box` call in
a decision.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 770 | A-013: the recompressor's planning read the jbrd box with `has_jbrd_box`, which answers False for a file it cannot open. A lossless JPEG archive held by another program for an instant was classified "not jbrd" and, with `--on-unknown convert`, re-encoded lossy and replaced in place (with `--delete-source` elsewhere, deleted after "verification"). The planning now reads `_jbrd_box_state`: None is `skip_unread` ("the jbrd box could not be read"), an error, the file left as it is. Same rule in `_jbrd_overwrite_refusal` (an unreadable existing output or source is refused), `_foreign_overwrite_refusals`, `_refresh_one_thumbnail` (error, never edited) and `_origin_marker_lines` (the file's error: no mark is written into what may be a jbrd container). | jxl_recompressor.py | Fixed |
| 771 | A-022: the encoder's overwrite guard read "could not open" as "not a jbrd archive" and let a run write over a lossless JPEG archive at a TIFF's output name. `_foreign_overwrite_reason` now refuses an unreadable box ("cannot tell whether it is a lossless JPEG archive"), whatever `OVERWRITE_GUARD` says, like the jbrd refusal itself. | jxl_tiff_encoder.py | Fixed |
| 772 | A-041: the transcoder's convert path at distance 0 on a JPEG (a jbrd archive) asked `has_jbrd_box` of its own fresh output before the metadata copy: unreadable for an instant, the XMP was rewritten INSIDE the jbrd container (djxl no longer rebuilt the JPEG), the run said OK and filed the checksum line. Now an unreadable box is the file's error, the output removed, no line. Every other decision of the transcoder reads `_jbrd_box_state` too, with None as that point's "cannot prove": the lossless transcode's check of its output and the jbrd recovery's input (error), the single-file route (error), the delete gates and keep reasons (keep), the overwrite filters (refused), the adoption of a lineless archive and `_archive_of` (not proven). Only the plan of where an auto run writes (`_auto_jxl_output`) keeps `has_jbrd_box`. | jxl_jpeg_transcoder.py | Fixed |
| 773 | A-042: auto mode split the JXLs with `has_jbrd_box`: a JPEG archive whose box could not be read went to the lossy group, and its pixel-decoded JPEG took the bit-exact recovery's place in `recovered_jpeg` (the next `--sync` kept it). Such a file is now an error of the run and joins no group (it still counts as an input for the collision check). | jxl_jpeg_transcoder.py | Fixed |
| 774 | A-008: without a jxlinfo answer (not installed, or installed and failing), the transcoder's gate took a float JXL (or one with extra channels) for a full copy of its 16-bit PNG and deleted it. The gates now also read the codestream header in Python (`_header_image_info`, common: bit depth, float, extra channels, animation, preview — checked against libjxl 0.13.0's reader and against jxlinfo on 576 files and on 4 360 bit-flipped headers it could compare); either reader saying "reduced" keeps the JXL, neither answering keeps it (`_integer_decode_keep_reason`, the owner's decision #4). A jxlinfo that is installed but fails is said once per run. | common, jxl_jpeg_transcoder.py | Fixed |
| 775 | A-009: the same in the decoder's delete gate: a float JXL was deleted behind a TIFF of 16-bit integers when jxlinfo was missing or failing (the failing case without a word). Same helper, same rule. | jxl_tiff_decoder.py | Fixed |
| 776 | A-004: the decoder's `--delete-skipped` read a decoded TIFF without a `jxlphoto-pixsum` record (decoded before v2.8.1) as "not edited": a retouched one deleted its JXL, the only copy of the untouched image. With `for_delete` (the gate and its dry-run preview) such a TIFF now keeps its JXLs ("decode it again with --overwrite"); the sync judges it as before (the owner's decision #7). | jxl_tiff_decoder.py | Fixed |
| 777 | A-007: the transcoder read a PNG export's pixel record only in an iTXt "XML:com.adobe.xmp" before the IDAT. A retouch saved by ImageMagick keeps the XMP in a zTXt "Raw profile type xmp": "no record", and a `--sync` with a newer master wrote over the retouch. The walk now goes to the IEND; any tEXt/zTXt/iTXt with "xmp" in its keyword that it does not read (or the standard one after the IDAT) is "cannot tell" and asked of ExifTool — REFUSED … EDITED. `_image_xmp_mentions` (the derivative check) reads the same way. | jxl_jpeg_transcoder.py | Fixed |
| 778 | A-043: the recompressor's keep-smaller swallowed an `OSError` around its verbatim copy (`except OSError: pass`): a copy that failed half-way (a full disk, Python 3.9–3.11) stayed at the output name, counted OK and "up to date" on every later run. Only the size comparison may fail quietly now; a failed copy is the file's error and nothing reaches the final name. | jxl_recompressor.py | Fixed |
| 779 | A-149: `_codestream_digest` and `_codestream_fingerprint` answered for a file cut right after a jxlp box (every later step refused it, through the integrity check). Both now answer None unless the jxlp indexes run 0, 1, 2, … with the "last" bit on the last one only (`_jxlp_sequence_complete`); an intact file's fingerprint — jxl-thumb's — is the same byte for byte (checked on every JXL of the test fixtures). A hardening: no file was harmed. | common | Fixed |

## Round-98 — a Ctrl+C reached the tools; an edited export was written over (2026-11-27)

Plan `261127_Fable_plan_pending-code` (items C4 and L2). Fixed with
`tests/test_ctrl_c_console.py` (a real console Ctrl+C, in a console of the
test's own) and `tests/test_export_pixsum.py` (real codecs), which fail on
v2.31.1-dev1.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 767 | #702 promised that after one Ctrl+C "the files in progress finish", but cjxl, djxl, ImageMagick and ExifTool shared the console and died of the same press: every file in progress was an error, its partial output removed. The wizard killed the backend at the first press, before its summary. The tools are now started in a process group of their own (`_OWN_GROUP`; ExifTool, which dies of the press all the same, also in a hidden console of its own, `_OWN_CONSOLE`), tracked as the script's `_LIVE_CHILDREN` and killed by the script on a press that stops at once (`_kill_live_children`); the wizard lets the backend end by itself (`_CHILD_STOP_GRACE` after a second press, a third kills at once). With the tools deaf to the press, the main thread's long waits (`as_completed`, a pool's `map`, `Popen.wait`) held the handler until a file completed: the main thread now waits in steps of `_WAIT_TICK` (`_as_completed`, `_future_result`), so a second press stops at once and no file starts after the first. | common, all four backends, wizard | Fixed |
| 768 | A JPEG/PNG the transcoder exported from a JXL carried the marks but nothing about its pixels: an editor keeps the marks, so a later `--sync` with a newer master or a changed derivative recipe wrote over a retouched export. Each export now records `jxlphoto-pixsum:c1:<md5>` of its coded image (`_coded_image_sum`, in its last metadata write); a run about to write over one whose image data no longer matches refuses that file (`_export_edited`), and `--overwrite` replaces it with a WARNING per file and a recap at the end. No delete gate reads it (#747 stays). | jxl_jpeg_transcoder.py | Fixed |
| 769 | A writer of `checksums.md5` killed while it held the lock blocked the folder for two minutes. The lock (`<db>.lock`) was the file's existence alone: a writer killed by force left it, and until it was 120 s old (`_MD5_LOCK_STALE_S`) every writer of that folder waited 30 s and dropped its line (fail closed) — a deleting run into that folder took 60 s for 4 JPEGs and deleted none ("KEEP (MD5 not confirmed)"); and two waiters that both judged a lock stale could each delete it, the second deleting the first one's new lock. On Windows the holder now keeps the lock file open with one byte of it locked and a marker in it: a waiter that finds the marker and gets the byte knows the writer is gone and takes the lock over in place (never deleted and created again), and the holder deletes the file only while it carries its own marker. An EMPTY lock whose byte is free (a writer killed between its create and its marker: roughly one kill in four to eight during a hold) is taken over in place once it is older than 10 s (`_MD5_LOCK_EMPTY_S`), under the waiters' 30 s, so no line is dropped; the 120 s rule stays only for an empty lock whose byte is held or cannot be tested (an older version's, a file system without byte locks). A creator refused its own byte for 2 s appends only while the lock is still empty — else another writer took it over: fail closed (the lock fix's review, S1/S2); an append starts on a new line when the file ends without one (a writer killed inside its append). Old code, in every release with the lock file; found by the real-photo battery of the dev2 round (third review, M1/S1). Tests: `tests/test_md5_lock_killed_writer.py`. | jxl_jpeg_transcoder.py | Fixed |

## Round-97 — Python 3.13's thread for a child's input (2026-11-27)

Found by running the suite on every Python from 3.9 to 3.15: on 3.13, 3.14
and 3.15 `test_run_captured_feeds_input_without_a_thread` failed. Fixed with
that test and two new ones (`tests/test_subprocess_capture.py`), which fail on
v2.31.0 under Python 3.13. No file the toolkit writes changes.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 766 | Round 45 (#473) keeps threads out of every codec call: under memory exhaustion a thread can fail in its start-up and `Thread.start()` then waits forever. `_run_captured` handed a child's input to `subprocess.run(input=...)`, which up to Python 3.12 writes it from the calling thread; since 3.13 it starts a thread on Windows to write it, so every full-size cjxl of the encoder (its PNG on stdin) and the transcoder's memory route started one. `_run_captured` now writes the input itself and waits with `Popen.wait(timeout)`, as `subprocess.run` did up to 3.12 (same timeout, a child that stops reading ends the write quietly); `_run_to_memory` shares the writer (`_write_stdin`). | common | Fixed |

## Round-96 — the recompressor's counts in the manifest table (2026-11-26)

Found by the owner on a real run: a JXL → JXL manifest with `--overwrite` that
rewrote every file without an error read `OK 0 | ovw 8438` in the wrapper's
table. Fixed with a test that fails on v2.31.0
(`tests/test_recompressor_summary_counts.py`). No file the toolkit writes
changes.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 765 | The manifest table reads "ovw" as part of "OK" (since v1.8.3 the encoder, the decoder and the transcoder count an overwrite in both; #257 aligned the transcoder's auto mode). The recompressor sent its re-encodes over an existing output in "ovw" only, so a `--overwrite` run showed OK 0, and a verbatim copy over an existing output (a jbrd archive, keep-smaller, a lossy ICC blob) in "OK" only. Its `--summary-json` now counts every file written in `ok` and every existing output it replaced, re-encoded or copied, in `overwritten`; its "recompressed" count includes the re-encodes over an existing output. The run's own `Done:` line is unchanged. | recompressor | Fixed |

## Round-95 — the sibling-rule sweep of rc7 (2026-11-23)

Found by a sweep of the published v2.31.0-rc7 by sibling rules — a proof one
script or direction requires and its twin does not (Fable, with four helpers;
every finding reproduced in hostile folders before it was cited); each fixed
with a test that fails on rc7 (`tests/test_sweep3_261123.py`). No rc7
regression was found. #746–#750 could cost a file or part of one in the setups
they describe, #751–#753 wrote files wrong, #754–#759 stopped a run (an error
per file, an exit 2 after the wizard's token, a question an unattended run
cannot answer), #760–#764 are messages and Ctrl+C handling. The files already
written are left as they are, with a recipe in `known_issues.md` where one
exists. An independent review of the fixes (Opus) found two holes in them —
W2's swap could still be cut by a second Ctrl+C or a kill, S3 let a script set
to delete run `--restamp-then-sync --delete-skipped` — and five smaller ones,
completed under their numbers ("review M1" …). Two findings stay as they are: a Ctrl+C typed in the console reaches
cjxl and ExifTool too, so the files in progress end as errors (no source is
deleted), and an export retouched since its decode is still overwritten by a
re-run (a pixel sum on the transcoder's exports, as the decoder has, is for a
later release).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 746 | A failed read of the profile a "skip" master carries in XMP (ExifTool killed, a timeout) was read as "no profile": the TIFF came out without an ICC tag, the run said OK, and `--delete-source` deleted the JXL, the profile's only copy. `extract_icc_from_xmp` raises on a failed read now; the group is an error and its JXLs are kept. | decoder | Fixed |
| 747 | A 16-bit PNG export the run did not write (skipped, already there) proved its master's deletion with `--delete-skipped`: an export the user had retouched since still carried the master's marks. Only an export THIS run writes deletes its master now; a skipped one keeps it, said per file. | transcoder | Fixed |
| 748 | A lossy JPEG → JXL encodes the first image of the JPEG only, and #641 kept a JPEG with an HDR gain map — not a Motion Photo (the video after the picture, `MotionPhoto`/`MicroVideo` in its XMP) nor any other data after the picture that no MPF index explains: `--delete-source` deleted them with it. Such a JPEG is kept (`_jpeg_trailer_keep_reason`), each encode warns — complete JPEG images after the picture (a camera's previews without an MPF index, as an Olympus writes) stay copies of the picture, as an MPO's (the owner's call) —, and the JXL no longer carries the `GCamera:MotionPhoto*`/`MicroVideo*` XMP that announced the video. Review: a CRLF or a doubled EOI after the picture is fill, and `MotionPhoto="0"` is no video; a Samsung trailer (`SEFT`) keeps its JPEG, said per file (fail closed). | transcoder | Fixed |
| 749 | A move out of staging to another drive is a copy, and #572's check of that copy lived in the recompressor's in-place swap only: after a copy that changed bytes without an error, the encoder, the decoder and the transcoder deleted their source on a proof made on the staged file. In a run that deletes, a copy to another volume is compared with the staged file (size and MD5) before the staged file goes and before it replaces anything; a mismatch is the output's error and the source is kept. | common | Fixed |
| 750 | A JXL with more extra channels than one alpha (another program's RGB + alpha + depth, a spot colour) was decoded to a TIFF or a 16-bit PNG holding the colour and one alpha, and `--delete-source` deleted it. Its extra channels (jxlinfo) make it "not a full copy" now (`_reduced_by_integer_decode`): kept. The toolkit's own RGB + infrared masters read "RGB+Alpha" and are not concerned. | decoder, transcoder | Fixed |
| 751 | The recompressor ran its delete gate after the Ctrl+C block: a press during the deletes raised between two deletes of a multi-page group, and every later run kept the other pages "for good" (only 2 of 3 pages in the run). The gate runs inside the block now, and a group's deletes run with Ctrl+C held: a press during them waits until the group is done. Review S4: after one press the gate's first pass starts no round-trip check (it ran all of them, then kept everything). | recompressor | Fixed |
| 752 | In place, a multi-page group was swapped page by page with nothing to undo: a page open in a viewer kept its original while its siblings were replaced — one document in two generations, held so by every later run. The swap is all or nothing now: each original keeps a second name (a hard link, `<name>.<id>.jxlphoto-swap`, so the page's own name never goes missing), the re-encode takes the page's name, and any failure puts every original back. Review M1: a second Ctrl+C or a kill could still cut the swap, and a kill could leave a page under the second name only — the swap runs with Ctrl+C held (`_run_with_ctrl_c_held`, common), a failure of any kind rolls back, and the next run removes a second name that is the same file as its page and names any other one (`_sweep_swap_leftovers`); review S5: every page is checked right before the swap (#559), not before the copies out of staging. | recompressor | Fixed |
| 753 | A failed read of the source's marks (ExifTool killed) gave an output without `jxlphoto-origin` (JP-17's class mark; the hidden generation `--on-regeneration` counts), the run said OK and deleted the only file that mark can come from. Each such file is named in a warning and a deleting run keeps it (`_origin_unread`); an empty answer is "cannot tell" too. Review S6: in place, replacing the source is deleting it — such a file, or a group holding one, is not replaced. | encoder, transcoder, recompressor | Fixed |
| 754 | The transcoder's ImageMagick route (resize, sharpening, colour conversion, a JPEG turned back to its original orientation, a lossy ICC blob) wrote the temp beside the final name, 37 characters longer than it: from a final path of 223 characters ImageMagick could not open it and every such file was an error (the suite failed on 14 tests with a long `--basetemp`). ImageMagick writes into the run's short temp folder now and Python moves the file (the same bytes, measured). | transcoder | Fixed |
| 755 | The recompressor's verbatim copies (policy copy, a lossy ICC blob, keep-smaller) were checked with the container walk, which refuses a bare codestream by design: another program's bare JXL was an error on every run. A verbatim copy is proven by its bytes now — size and MD5 against its source — and the delete gate takes that proof for such a copy. | recompressor | Fixed |
| 756 | The wizard charged the HHMM token for three runs the child then refused with exit 2: [D] with an output profile on JPEG → JXL (refused only on the decode routes), [D] on a 16-bit PNG export with `--bit-depth 8` or `--format jpeg` in the expert flags (the wizard read its own depth), and a lone `--delete-skipped` in the expert flags, inert for the wizard and refused by the children's derivative and restamp checks. The wizard follows the child's rule and its parse of the flags; a lone `--delete-skipped` is inert in the children too, as their help says. Review M2: the encoder's `--restamp-then-sync` refusal then read the flag alone, and a script with `DELETE_SOURCE = True` at its top ran it deleting; it reads the effective delete. | wrapper, transcoder, recompressor, encoder | Fixed |
| 757 | A rewrite of a JPEG archive whose new self-hash line could not be filed (`checksums.md5` held by another program, a kill between the swap and the line) left the old line, and the archive read as "swapped" for every deleting decode, on every run. A self-hash that names other bytes falls back to the reconstruction proof, and `--repair-jbrd` re-files such a line (hashed before and after the reconstruction). | transcoder | Fixed |
| 758 | A custom folder name in the settings hid the user's own files, said at INFO only: a decoder set to restore into the exports' folder (`EXPORT_TIFF_FOLDER = "TIFF16"`) hid every export from the encoder's mode 6, a recompressor `JXL_FOLDER_NAME = "JXL"` every master in a "JXL" folder. The skip stays (a decoded TIFF archived again at a lossy distance loses a generation; #710), and a WARNING names the setting and the way out. Review S7: only for the files with no source beside the folder or in a sibling one — a folder of the tool's own outputs, the common case, warned on every run. | encoder, recompressor | Fixed |
| 759 | The wizard knew modes 0/8 and mode 2 as in place: mode 5 run AT a folder named `JXL_recompressed`, or mode 6 at `<marker>\16B_JXL_small`, put every file back on itself with no confirmation and no `--delete-confirm-off`, and an unattended preset ended with exit 3 at the child's question. Modes 3–7 ask the recompressor's own plan now. Review S3: `_policy_delete` and the manifest's per-row answer asked another helper, which knew modes 0/2/8 only — all three ask the plan, under the run's marker and its expert flags. | wrapper | Fixed |
| 760 | The [D] panel of Restore TIFFs and Export PNG 16-bit said every JXL would be deleted, while the children keep JPEG archives (#745) and masters carrying their TIFF's tags (#734: most TIFF exports have an IPTC block). The panel says what is kept. | wrapper | Fixed |
| 761 | A Ctrl+C during the encoder's planning (the page analysis, the sync byte check) waited for every queued file (37 of 40 analysed after the press). The queued work is cancelled; the files in progress finish. | encoder | Fixed |
| 762 | Two quick Ctrl+C during one group's deletes in the decoder cut the group: page 0's JXL gone, pages 1–2 left, and every later deleting run refused the group. A press during a group's deletes waits until the group is done; then a first one stops the run as before and a second one raises. | decoder | Fixed |
| 763 | An ExifTool killed while it rewrote one of the run's temps left `<temp>_exiftool_tmp` beside the output, which no sweep knew and a failed serve job answered as one of its outputs. Swept like the run's own temps, never an output. | all | Fixed |
| 764 | Messages: after a staging unlink that failed once the copy was complete, the #624 line said "the file under that name is the OLD one" (it was the new one) and asked to move the file; a run sharing its staging folder with a live run called that run's waiting outputs failed conversions; the decoder's cause of a failed copy (a killed `dc:Relation` read, a provenance write) was a WARNING, so a serve answer's `error` carried "see above" only; a failed MIE dump said nothing after its colon. | all | Fixed |

## Round-94 — the targeted review, after rc6 (2026-11-22)

Found by a targeted review of the parts the two sweeps had not read in full:
the transcoder's auto mode and `--repair-jbrd` with the wizard's menus 6–8,
and the derivatives, `--provenance adopt` and restamp of the other three
scripts (two Opus reviewers, every finding reproduced on real photos in
hostile folders); each fixed with a test that fails on rc6. #732–#734 and
#745 could cost a file in the setups they describe; #729–#731 wrote files
wrong (scans). The files already written are left as they are, with a fix by
hand in `known_issues.md` (the owner's call). An independent review of the
fixes (Opus) found #745 — older than rc7, the decoder's side of #692/#733 —
and seven holes in the fixes themselves, completed under their numbers
("review S1" …). Three findings stay as they are: a transcoder re-derive does
not check which master the existing derivative came from, an auto
`--from-jxl --format jpeg --delete-source` still asks the strict HHMM token
(the owner's calls), and the wizard's manifest walk still reports a mode-6/7
JPEG → JXL row whose JPEG export and camera JPEG share a name as a collision,
which the transcoder itself now resolves (the review's N2). `--restamp-moved`
was quadratic in the number of outputs (18.5 s at 20 000): a speed fix, in
the version history.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 729 | A TIFF page with a 4th sample and no `ExtraSamples` tag (VueScan's RGBI scans: RGB + infrared, no tag at all) got no `jxlphoto-extrasamples` marker, and every later step took the infrared for alpha: the master's Explorer thumbnail nearly white (mean 158 instead of 27), the recompressor's sRGB copy RGBA and 40 % opaque on average, the decoder's TIFF declaring `ExtraSamples` 2 (and an encode of it recording real alpha). Such a page is recorded as `0`, unspecified, as TIFF 6.0 reads a missing tag. The masters already written: a fix by hand in `known_issues.md` (tested on a real rc6 master). | encoder | Fixed |
| 730 | A SilverFast scan's infrared page (`jxlphoto-subfiletype:4`, full size, grey) got a delivery copy: the recompressor's derivatives and the transcoder's resized or colour-converted JPEG/PNG made a grey "photo" of the IR in every delivery folder, next to an incomplete group. Derivatives skip a mask page now like a thumbnail page (`_is_mask_page`, common); a plain recompression keeps it. Review N4: only a page other than the first of a split counts (a single-page TIFF flagged as a mask is a photo). | recompressor, transcoder | Fixed |
| 731 | The cautious ICC test always ran on a colour image: cjxl refuses a GRAY profile on one ("Gray color space not permitted on RGB PNG"), twice, and the verdict "skip" was cached: the lossy master of a grey TIFF with a grey profile kept it in XMP only, its codestream sRGB grey — gamma 1.8 shown with the sRGB curve by a viewer. A grey profile is tested on a grey image (as the recompressor's probe does), and the cache key's test generation is `t=3`, so the cached verdicts are tested again. Review S4: an RGB page carrying a grey profile keeps it in XMP only (cjxl refuses that PNG; the probe may now say "embed"); review S5: the 16-bit grey probe reads its decode at 16 bits (convert("RGB") clipped it at 255, so it could never fail on brightness). | encoder | Fixed |
| 732 | `--provenance adopt` proved an unmarked archive with the delete gate's 20 dB floor: a burst frame of the same name (25.8 dB from the archive) was stamped as its source, and the run deleted that TIFF (`--delete-skipped`) or, with a newer TIFF, overwrote the other photo's only archive. A lossless archive must now decode pixel-identical, a lossy one reach `ADOPT_MIN_PSNR` (35 dB, a new safety setting: masters measure 41–65 dB, unrelated photos 10–12 dB), and a `DateTimeOriginal`, `SubSecTimeOriginal` or `ImageUniqueID` both files carry that differs refuses it; the archive's own kind (jxlinfo) decides the comparison, not the run's distance. Review S7: the capture-time check runs with `--no-adopt-scan` too. | encoder | Fixed |
| 733 | The JXL → JPEG recovery deleted the archive on `djxl --reconstruct_jpeg`'s exit 0: djxl 0.12 and 0.11 rebuild another JPEG, with exit 0, from an archive cjxl 0.13 wrote with its defaults (#669; 4 of 7 probed), so a lineless such archive (another program's, a `.jxl` copied alone) was deleted and the original JPEG with it (in auto mode too). An archive is deleted now only when the recovered JPEG matched its `checksums.md5` line in the same run — for a skipped JPEG too; without the line, or with `--no-verify`, it is kept, said per file. | transcoder | Fixed |
| 734 | A 16-bit PNG export (`--force-convert --decode --format png --delete-source`, the wizard's Export PNGs with [D]) replaced a master carrying `jxlphoto-tifftag` tokens — an IPTC block (14 of 14 TIFF16 fixtures), Photoshop resources, a scanner's private tags — which a PNG cannot hold: once the TIFF was gone, they were gone. Such a master is kept now (`_lossy_decode_keep_reason`); `metadata_written.md` said a PNG carries the IPTC marker. | transcoder | Fixed |
| 735 | Auto mode with `--to-srgb`/`--icc-profile` sent a jbrd JXL to the bit-exact recovery: a ProPhoto or Display P3 JPEG archive came out in its own profile, `2 OK`, no warning, while the lossy masters were converted (the wizard's Export JPEGs with Convert to sRGB). A colour conversion sends the archives to the convert group like a resize, and `_auto_jxl_output` (the wizard's plan) follows. Review N1: a folder run with `--decode --to-srgb` (routed to the bit-exact recovery) says the conversion has no effect, like `--force-transcode`. | transcoder | Fixed |
| 736 | The encode direction knew only the shipped names of the transcoder's own output folders: with `RECOVERED_JPEG_FOLDER = "JPEG_back"` every auto run archived the last run's recovered JPEGs again, one folder deeper; `--export-jpeg-folder` and `--output-name` were not read. And a mode-6 JPEG run archived the toolkit's own JPEG exports (`jxlphoto-derived`, `_EXPORT\JPG_web`) next to the real archives, and with `--delete-source` emptied the export folder. The search reads the names this run has (`_decode_output_folder_names`), and JPEG/PNG exports are left out in mode 6 and mode 7 without a subfolder (#602 mirrored; the mark read from the XMP segment in Python, `_image_xmp_mentions`, only where the run writes or deletes). Review S2: the mark is read also for a source whose output another source shares, and with `--overwrite` (a camera JPEG and an export of one name: every run after the first aborted, "Duplicate output destination"); review S3: mode 4's folder is the token wherever `_replace_suffix_token` puts it (`shoot JPEG_recovered`, `JPEG_recovered_shoot`), not only at the end after `_`; review N3: the plan reads `--export-jpeg-folder` from the arguments too. Second review R1: auto mode plans its JPEGs and PNGs apart, so a camera JPEG and a PNG export of one name still aborted from the second run — the run reads the mark of every source whose output another group shares (`_label_shared_exports`); R2: a folder name from the settings is skipped only in the mode that writes there (RECOVERED_JPEG_FOLDER and a non-default `--output-name` in modes 1/3, the run's `--export-jpeg-folder` in modes 6/7), and mode 4's token only when it differs from the token the encode reads (JPEG_SUFFIX_TO_REPLACE): with a symmetric setup (`JPEG_SIBLING_FOLDER` or `JPEG_SUFFIX_REPLACE_DEC` = "JPEG") the user's own JPEG folders were skipped in every run, nothing archived, exit 0. | transcoder | Fixed |
| 737 | The documented `--sync` resume of an auto folder (README, mode 8) exited 2 on every run: a JPEG and its own archive are each the other's output, so one is always "newer" — "Output would overwrite another input". Such a pair is up to date now when the archive's `checksums.md5` line is the JPEG's MD5 (`_archive_pairs_up_to_date`), neither file written; without the line or with `--overwrite`, judged as before. Review S1: the pair leaves the convert list too (with a colour conversion or a resize the archive sat there, REFUSED on every run) and the archive must carry a jbrd box; review S6: only a pair the run would write is proven (every auto run hashed every JPEG beside its archive), and a colour conversion or resize, whose copy would land on the original. Second review: the archive must be bound to its line by its content (its self-hash line, else a reconstruction: `_archive_of`), and an archive alone whose copy would land on the JPEG it archives (`--from-jxl --to-srgb` in place: the JPEG is not planned) is left as it is too (`_archives_onto_their_jpeg`), where the derivative check refused it on every run. | transcoder | Fixed |
| 738 | `--repair-jbrd` called "OK" any archive djxl rebuilt something from (with djxl 0.12 an archive of #669's kind rebuilt another JPEG: OK, exit 0, while the recovery then failed its MD5), and a file it could not read was "without jbrd (not applicable)". With its `checksums.md5` line the rebuilt JPEG must be the one it names (`REBUILDS ANOTHER JPEG`, an error); a file that cannot be read is `COULD NOT BE READ`, an error (`_jbrd_box_state`, common). | transcoder | Fixed |
| 739 | A recompressor derivative whose djxl wrote neither `--icc_out` nor `--orig_icc_out` went on as if decoded in the file's own space (the XMP profile assigned): `_derive_pixels` read "cannot tell" as "same space". Refused now, as `_recompress_encode` and the decoder do. | recompressor | Fixed |
| 740 | A failed `--provenance adopt` stamp was logged at DEBUG only ("stamped 0 of 1" said nothing more). A warning with its reason now; the gate keeps such a source, as before. Review N6: the line says the output stays without provenance marks (its source may still be judged by its own check). | encoder | Fixed |
| 741 | #701's rename of a failed JXL to `<stem>_jxlphoto-error.jxl` could fail (the previous error file open in a viewer, as the message invites): the failed JXL kept its final name and the next `--sync` took it as up to date. `<stem> (2)_jxlphoto-error.jxl` and on are tried, never over a file, then the failed JXL is deleted (this run wrote it; the source is kept). | encoder | Fixed |
| 742 | In place, a page of a multi-page group whose re-encode was no smaller (keep-smaller, a "skipped") held the whole group — right, by the all-or-nothing rule — but the line said a sibling "did not convert this run", as for a failure. It names keep-smaller now, and `--no-keep-smaller`. Review N5: a group held by a policy that keeps a page as it is says so too. | recompressor | Fixed |
| 743 | `--repair-jbrd`'s REPAIRED and EXIF MADE READABLE lines said "checksums.md5 updated" without looking at the write, which returns False when the db is held by another program (the gates then fail closed). They say when the update failed. | transcoder | Fixed |
| 744 | Menu 7 (JPEG archives) asked "Audit only?" before saying the folder did not exist, and refused a single `.jxl`, which `--repair-jbrd` accepts, as "Folder not found". Review N7: the line after a non-zero exit names the audit's three kinds of problem; an existing file that is not a `.jxl` is named as such. | wrapper | Fixed |
| 745 | The TIFF decoder's `--delete-source` deleted a lossless JPEG archive (a jbrd JXL) after writing a TIFF of its pixels: the original JPEG's bytes — and an MPO preview or an HDR gain map after its image — went with it (rc6 too; the decoder's side of #692 and #733, found by the review of rc7's fixes). Modes 0–5 and 8; modes 6/7 leave the transcoder's `JXL_jpeg` out. The decoder's gate keeps a jbrd JXL, and one whose box cannot be read (`_jbrd_box_state`). | decoder | Fixed |

## Round-93 — the second sweep, after rc5 (2026-11-22)

Found by a second independent sweep, of v2.31.0-rc5 (Fable; the wizard read by
two more agents, every reproduction run again before it was cited), each fixed
with a test that fails on rc5. #713 is a regression of rc5 itself (#696's
review fix N1); #712 could cost already-converted originals in the setup it
describes; the rest close unusual combinations, most of them in the wizard.
One finding is left as it is, the owner's call: a preset saved before rc5 can
still replay the [D] answers #706 stopped saving (the owner's presets are
clean). The plain recompression's cjxl now gets its share of the cores too
(15 % faster, the same files) — a speed change, in the version history.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 712 | A lossy manifest (JPEG → JXL, JXL → PNG/JPEG) with Delete source and Delete skipped: the answer "no" to "Delete already-converted originals anyway?" was ignored. The wizard said "Already-converted originals will be KEPT", but each row's options were a copy made before the question, every child got `--delete-skipped` and deleted the JPEGs it had converted before (each had its provenance mark: the originals the user kept were the loss). The rows' options are made again after the answer. Already in rc4. | wrapper | Fixed |
| 713 | rc5's own fix for a later page of a multi-page TIFF (#696, review N1: `-IFD0:all<IFDn:all#`) copied the page's EXIF through the PRINTED form of the values: the master of page 1 and after came out with a wrong Orientation — 3 ("Rotate 180", matched by the "1" in it) where the page said 1 or 8, page 0's where it said anything else — and with page 0's ResolutionUnit. The decoder with `--no-reconstruct-multipage` and the transcoder's JPEG of such a page then turned the photo upside down; the whole TIFF rebuilt by the decoder (photo-backup's restore) did not change. The value is copied on both sides now (`-IFD0:all#<IFDn:all#`), in a `%` folder too, where page 2 and after had taken other pages' values since #696 — page 0's Orientation and resolution, page 1's Make, Artist, PageNumber… (the MIE container holds IFD0 and IFD1 only: the page's values are put in its IFD0 and copied from there, reviews S5 and second S2). In v2.31.0-rc5 only: `docs/known_issues.md` lists every later-page master rc5 wrote (review S4). | encoder | Fixed |
| 714 | The transcoder's resized, sharpened or colour-converted JPEG/PNG of an RGB+IR scan (4 samples, ExtraSamples 0) took the IR as alpha: the resize weighted the colour by it (red, not purple: `[233, 1, 1]` against `[117, 0, 117]`) and a PNG copy carried the IR as its transparency. #695 fixed the recompressor's derivatives only. The IR is left out of every transcoder derivative now, with its `jxlphoto-extrasamples` marker; a faithful decode keeps the JXL's channels (owner's decision). | transcoder | Fixed |
| 715 | Two manifest rows whose Sources are FILES of one folder with one stem (`DSC_0001 (2).tif`, `DSC_0001 (2).tiff`) write one `DSC_0001 (2).jxl`, and the collision walk was skipped ("no two entries can share an output folder": a file Source counted as its own tree, while its output lands in its folder): the second TIFF was never archived, or, with the guard off and Overwrite, it replaced the first one's master. A file row's tree is its folder now, which also lets the "one row's output is another's Source" step see a file row. | wrapper | Fixed |
| 716 | A script setting changed in menu S reached a job only after the wizard was restarted: the script module the wizard had imported kept the value it read at its import, and the wizard sent that old value on the command line (`--multipage-mode split` after the overlay said `split_all`), where it wins over the file. #709 had fixed the task memory's side; its test set the module's attribute itself. Menu S applies the file again to the scripts the wizard has loaded (`_refresh_child_overlays`, from the values each script had before the overlay), and the decoder's and the recompressor's list of the other tools' folder names is made again (review S3). | wrapper, all four | Fixed |
| 717 | The task memory's shortcut for a config saved before it existed (#704) read the last job's task from its conversion, and `jxl_to_jpeg_auto` belongs to two tasks: after an "Export JPEGs" job in auto, the first "Get the original JPEGs back" job took the export's settings (its JPG_web folder, quality 70, the forced decode) — with a config of rc5 too, until a recovery had run once. The shortcut applies only to a config with no task memory at all, and never to that conversion. | wrapper | Fixed |
| 718 | Menu 9's "Distance for TIFF → JXL" changed the distance of the last job whatever its task: "Repeat last job" of JXL → JXL copies at d=1 ran at the new TIFF default. It is the last job's only when that job archived TIFFs, and only that task's memory forgets its own. | wrapper | Fixed |
| 719 | A staging folder changed in menu 9 did not reach the next job once a job had run (the last job's won), and "none" could not clear it. Menu 9 hands the new folder to the next job, like the workers and the effort. | wrapper | Fixed |
| 720 | A preset or "Repeat last job" of a mode-6/7 job ran with the export marker menu 9 named on the day of the replay: the job kept its marker only when it differed from the wrapper's. The marker a mode-6/7 or manifest job ran with is saved with it now (owner's decision: a preset repeats what its job ran). | wrapper | Fixed |
| 721 | "Repeat last job" (or a preset) of a mode-2 job: the panel never showed the output folder, and the same input folder typed another way (a `\` at the end) was "another folder" to a text comparison, so the outputs went to `<parent>\output` instead of the folder the job chose. Folders are compared as paths now, and the output folder is shown before the run and after the folder question. | wrapper | Fixed |
| 722 | The Explorer thumbnail made from the FILE of a lossy master whose profile went to XMP only (the encoder's "skip": the codestream says sRGB) came out in the wrong colours (a real SFprofT scan: `[30.6 27.0 30.3]` against `[19.7 23.1 30.4]`) — in the recompressor, the refresh and the encoder's fallback; rc5's thumbnail made from the image in memory was right. A decode in the file's own space takes the profile the master carries in XMP when it fits the pixels, as the transcoder's direct decode does (#568). Only the thumbnail; since v2.16.0. | encoder, recompressor | Fixed |
| 723 | A JXL → JXL manifest row in mode 2 with its Destination INSIDE its folder Source puts the JXLs already there back on themselves (in place): the recompressor asked its own HHMM in the middle of the manifest, and with no stdin the row was "Cancelled" while the run, `--run-preset` included, exited 0. The wizard asks the recompressor's own plan for such a row (`_folder_row_replaces_files`): its in-place confirmation is asked up front, refused unattended; and a cancelled row of an unattended manifest is not a success. (#708 had closed the FILE Source.) The same test now decides the direct run's and the preset's confirmation (`_jxl_run_replaces_in_place`, review M1: the fix's own first version sent the child `--delete-confirm-off` for such a direct run without asking anything, and the output folder's JXLs were re-encoded in place — never released); each manifest row keeps the answer its confirmation covered (`_in_place_planned`, second review S1: a row filled by an earlier row of the run got the flag without one), and a derivative or a rename in such a layout is refused before the token (second review N1). | wrapper | Fixed |
| 724 | One manifest row with a Source that is not there (a drive not plugged in) stopped every other row, and the message called it "a WRAPPER bug … not a problem with your files": the child refused the row as a usage error (exit 2). That row is an error of its own now — the others run and the run ends with an error (owner's decision). A CSV saved by Excel with `;` between the columns is refused when the manifest loads, with a message that names the separator. | wrapper | Fixed |
| 725 | A `--delete-source` typed in the expert flags passed checks that [D] meets before the HHMM, and the child refused the run after the token (exit 2): with the overwrite guard the task remembered as "off", next to `--restamp-then-sync`, with a derivative typed in the flags (`--resize-long`, `--output-icc`, also in place), and in a manifest of rows that never delete (a lossy decode, an OutputICC row: "a WRAPPER bug" in the message). Such a delete counts like [D] now (owner's decision): the option rules see it — and every other registry option typed in the flags (`_flags_set_options`, the child's own parse; review S1: `--restamp-then-sync`, `--exiftool-ignore-minor`), the guard stays on (said), a derivative in the flags is refused before the token (the JPEG → JXL convert too; not a profile on the bit-exact route, which ignores it, review N3), so is the decoder's `--none` and a maintenance mode typed there (`--restamp-moved`, `--refresh-explorer-thumbnails`: second review N3; a lone `--delete-skipped` conflicts with nothing, N2), and a manifest whose rows cannot all delete is refused before it. Two cosmetic ones with it: the review said such a delete was "chosen with [D]", and a [D] manifest whose every row loses its delete asked the "will be DELETED" token. | wrapper | Fixed |
| 726 | A manifest CSV with a cell over 128 KB stopped the wizard with a Python traceback (`csv.Error`). It is refused with a message now, in the manifest viewer too. | wrapper | Fixed |
| 727 | A distance typed as `nan` was taken as 0 — lossless — without a word (`inf`: the top of the range). Such a value is "not a number" now, and the default is kept. | wrapper | Fixed |
| 728 | Menu 9 asked "Confirm before delete?" and saved the answer, which nothing read: every delete asks for its HHMM token, and a "no" there promised otherwise. The question is gone (the field stays in old configs, unread). | wrapper | Fixed |

## Round-92 — the full sweep of rc4 (2026-11-22)

Found by an independent full sweep of v2.31.0-rc4 (Fable, its reproduction
scripts run on real photos in hostile folders), each fixed with a test that
fails on rc4. Most close unusual combinations; #690–#692 could cost an archive
in the setups they describe. Independent reviews of the fixes before the
release found holes in them, fixed under the same numbers ("review …").

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 690 | The recompressor read a file whose encode-record read failed (the planning batch stalled, timed out or gave no entry for it) as a file with no record — "unknown origin", converted by default (`ON_UNKNOWN`) — so a lossless film scan was re-encoded lossy IN PLACE with exit 0, past the film-scan, regeneration and downgrade guards. "Cannot tell" is not "no record" (#563's rule): such a file is now left as it is and counted as an error (`unread` in `_read_encode_params_batch`, action `skip_unread`; the dry run counts it as one too, review N3). | recompressor | Fixed |
| 691 | In the transcoder a JXL → PNG/JPEG with its colour converted (`--to-srgb`, `--icc-profile`) was not a derivative: a 16-bit sRGB PNG carried the master's `jxlphoto-src`/`srcsum`, and a later run with `--delete-source --delete-skipped` took it for the master's copy and deleted the ProPhoto JXL (the same run with `--to-srgb --delete-source` too). A colour conversion is now a derivative there as in the recompressor (owner's decision, 2026-11-22): `jxlphoto-derived`, no src/srcsum, never deletes its source (`_COLOUR_DERIVATIVE`, `_derivative_output`; `--to-srgb` alone counts at planning too). For the files older versions wrote: the delete gate keeps a master whose 16-bit PNG has another profile than the one it carries in XMP (a faithful decode embeds exactly that profile), and a colour-only run leaves to the skip logic, instead of refusing, an existing output whose marks name THIS source (review S1, S7; forced to re-derive, it overwrote faithful exports and their retouches — second review M1); a keep check that raises, or a JXL the gate cannot read, keeps its source (review S3, N4). | transcoder | Fixed |
| 692 | A JXL holding a JPEG archive (`jbrd`) decoded to a 16-bit PNG with `--force-convert --decode --delete-source` was deleted once the PNG was written, and the JPEG it held with it — an Ultra HDR gain map included (#641's class, the other direction). A `jbrd` JXL is now kept by every pixel decode; only the bit-exact recovery (`--force-transcode`) deletes it (`_lossy_decode_keep_reason`). | transcoder | Fixed |
| 693 | With `ICC_PNG_STRATEGY = cautious`, an ICC probe that could not RUN (cjxl or djxl failed or timed out under load) was cached as "unsafe": every later lossy master with that profile, distance and cjxl version went out without the ICC in its codestream (viewers showed it in sRGB; the decoder restored the profile from XMP), said by a DEBUG line only. A probe that did not run is now "cannot tell": nothing is cached and that file keeps its profile in XMP only, the way that always encodes, with a warning; a cjxl that REFUSES the profile (its own error exit, twice) stays the verdict "skip", cached (review M2: read as "cannot tell", such a profile failed the real encode on every run); the probes' timeouts read `CJXL_TIMEOUT` (they were the literal 120). | encoder | Fixed |
| 694 | When `cjxl --version` failed or timed out (10 s), the libjxl 0.13 protections went off without a word: JPEG archives without `--jpeg_reconstruction_lfs=0` (#669: djxl 0.12/0.11 rebuild another JPEG) and lossy encodes that drop an all-opaque alpha (#670). The probe tries again with more time (`_VERSION_PROBE_TIMEOUTS`, 10 then 60 s), and a run that encodes with a cjxl version still unknown says so in a WARNING that names both (`_warn_if_version_unknown`; owner's decision: warn, not refuse; not in a decode-only run, second review N5). | encoder, transcoder, recompressor | Fixed |
| 695 | The recompressor's derivative of an RGB+IR film scan (4 samples, ExtraSamples 0) treated the IR as alpha: the resize weighted the colour by it (red and blue columns at 50 % came out red, `[49984, 0, 0, 32768]`) and the derivative came out RGBA. A channel whose `jxlphoto-extrasamples` says it is not alpha is dropped before the conversion now, and the derivative is RGB, without that marker. | recompressor | Fixed |
| 696 | Page 0's master of a multi-page TIFF took the LAST page's value of the EXIF tags several pages carry (`-exif:all#` reads every IFD and a later one wins): `Artist`, `PageNumber 1 2` from page 1; an 8-bit SilverFast scan lost `CompressedBitsPerPixel`; the decoded TIFF the same. Not new in rc3: the `-exif:all` before #684 did it too. Page 0's own IFD wins now (`-ifd0:all#` after it, in the MIE container of a `%` path too), and a later page's master takes its own IFD (`-IFD0:all<IFDn:all#`, review N1; in a `%` path pages 0 and 1, all a MIE container holds). | encoder | Fixed |
| 697 | A caption with a `|` in dc:Description or UserComment was rewritten by the encode-record clean-up even where no record was: `Tokyo\|Kyoto` → `Tokyo \| Kyoto`, `A \|\| B` → `A \| B` (`_strip_encode_params` split and re-joined every field). Only the toolkit's own record blocks are taken out now; the rest of the field stays byte for byte (the rule for an orphan `gen=N` at the field's end stays). | encoder, recompressor | Fixed |
| 698 | A TIFF's private tags from 65000 up did not come back from their `jxlphoto-tifftag` tokens: ExifTool knows those codes by name (65000 is Adobe Camera Raw's OwnerName), and the decoder's EXIF copy, which runs after the tokens are written back, moved or removed them. The copy now leaves out the tags the tokens restore (`_restored_tag_exclusions`), and a command of its own puts back the camera's ExifIFD tags of the same names (`_restored_tag_exif_copy`, `-wm cg`; review S4: WhiteBalance, Contrast, OwnerName, SerialNumber — excluded by group instead, the raw tags were deleted). | decoder | Fixed |
| 699 | A TIFF re-exported (or rewritten) while its page was being encoded, in a run without `--delete-source`: the master held the old pixels with a date newer than the new TIFF's, and every `--sync` after it said "up to date". The encoder now compares the TIFF with what its page read, before the JXL takes its name — an error, and the next run archives the new version (only the delete gate asked before). Against the page's own read, not the planning's (review S8: a TIFF re-exported while it waited in the queue was thrown away as "old"); a TIFF gone meanwhile keeps its JXL (review N5). | encoder | Fixed |
| 700 | The Explorer thumbnail of an RGB+IR scan was flattened on white through its IR channel, taken as alpha: the centre of the test image came out (151, 187, 143) instead of (48, 118, 32). Only the thumbnail — the photo was right. An extra channel that is not alpha is left out of the thumbnail now. | encoder, recompressor | Fixed |
| 701 | With `--delete-source`, a JXL that FAILED its round-trip check in the delete gate stayed as the master: the TIFF was kept, but the run said `Done: 1 OK`, exited 0 and the next `--sync` took the failed JXL for up to date (without a delete the same failure was an error with no JXL). It is now an error of the run (exit 1), and each failing page's JXL stays beside its TIFF as `<name>_jxlphoto-error.jxl` (owner's decision; every page, second review S3), so the next run encodes the TIFF again; the decoder, the recompressor and the transcoder never take such a file as a source (`ERROR_SUFFIX`). An output that already existed (a skip) keeps the warning it had, and so does a check that could not reach a verdict (djxl killed, a locked file: review S2). | encoder, decoder, transcoder, recompressor | Fixed |
| 702 | Ctrl+C during an encode, a decode or a transcode did not stop the run: the pool waited for every queued file (12 of 12 converted after a Ctrl+C at the 2nd) and the run ended without its summary. Now no file starts after the first Ctrl+C, the files in progress finish (nothing is left half done), no source is deleted after it (every delete gate, the recompressor's too), the summary is printed and the run exits 130; a second Ctrl+C stops at once, also after another abort (`_ctrl_c_finishes_the_run`, `g._ctrl_c_seen`), each gate reading the flag again right before a delete; a press during a run's planning still stops at once — in the transcoder too, whose handler goes in before its commands' planning, unarmed until their own reset (review M1, S2, S5; second review N1, N3). The wizard was not concerned: it stops the whole process tree. | encoder, decoder, transcoder, recompressor | Fixed |
| 703 | The decoder never redid a TIFF restored from an incomplete page group: with page 1's JXL missing it wrote a 1-page TIFF (a warning, exit 0), and when the page came back with its old date, smart sync said "TIFF up to date". A TIFF with fewer full pages than its group's JXLs is decoded again now (`_fewer_pages_than_group`, thumbnail entries left out of the count, review N2; a TIFF it cannot read counts as short). | decoder | Fixed |
| 704 | A new job in the wizard started from the last values of ANY task: after an 8-bit PNG export, "Restore TIFFs" with Enter asked the decoder for 8-bit TIFFs (`last_bit_depth` was one field for two tasks). Each task starts from its own last run now (`ToolConfig.task_memory`, `_task_memory`; the staging folder and the workers stay the last job's, properties of the PC); after the update, the first new job of a task starts from the last job if it was that task, else from the Settings and the scripts' settings. | wrapper | Fixed |
| 705 | After JXL → JXL copies made into `sRGB_JXL` (mode 6), an "Archive TIFFs" job in mode 6 with Enter wrote the MASTERS into `sRGB_JXL`: the output folder offered was the last job's, whatever its task. It is the same task's now (#704). | wrapper | Fixed |
| 706 | A job's [D] answers rode into later jobs: `--provenance adopt --no-adopt-scan` of a job only simulated and cancelled went into "Repeat last job" and into the preset of a later sync job that had run without them — the save left alone every field a run did not set. The last job saved is the run now: those answers are cleared before each save (`_RUN_SCOPED_SESSION_FIELDS`), and a [d] followed by [r] keeps them (they are read, not consumed). | wrapper | Fixed |
| 707 | "Repeat last job" of a [D] job added `--no-overwrite-guard` from an earlier job's answer, a pair every script refuses (exit 2) — after the HHMM had been asked. The save no longer keeps it (#706), and the replay of a session saved before keeps the guard on for a run that deletes (a warning on the screen). | wrapper | Fixed |
| 708 | Two manifest holes. (a) `--export-marker` in the expert flags was not seen by the decision to skip the collision check ("Collision check: skipped"), and two rows wrote one file, `OUT\16B_JXL\foto.jxl`: #664 had moved the walk to the run's argv, not that decision; it reads each row's marker from the child's parse of the row's command line now (`_row_plan_markers`). (b) A JXL → JXL row with a FILE as Source and its folder as Destination, in mode 2, was not seen as in place, and the recompressor replaced the source without the wizard's confirmation; the wizard asks the recompressor's own plan now (`_recompressor_replaces_file`). | wrapper | Fixed |
| 709 | A script setting changed in menu S (the overlay, e.g. `MULTIPAGE_TIFF_MODE`) never reached a wizard job once a job had run: the wizard sent the last job's value on the command line, and "script default" chosen on [a] lasted one run. A task's remembered value that equals the script's setting is kept as "the script's own" now (`_script_own_fields`), so the next job follows the setting; a default changed in the Settings menu reaches every task too (review S6). | wrapper | Fixed |
| 710 | The recompressor's recursive finders skipped its own output folders by their SHIPPED names only: with `JXL_FOLDER_NAME` (or `CONVERTED_JXL_FOLDER`, `JXL_SUFFIX_REPLACE`) set to another name in the overlay, the second run took the first run's outputs as sources (`JXL\JXL_web\JXL_web\a.jxl`). The names come from the settings now (`_own_output_folder_names`) — the "settings are never hardcoded" rule. | recompressor | Fixed |
| 711 | The jxlinfo notes said once per run (`_JXLINFO_NOTES`) crossed `--serve` jobs: a note came out in the first job of a process only. They are emptied with the other per-job caches now (`_SERVE_FILE_CACHES`). | decoder, transcoder | Fixed |

## Round-91 — error messages on one line, a long TMP (2026-11-22)

Two found by photo-backup while it moved to `--serve`; neither changes a file
the toolkit writes.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 688 | A tool's error text in a message was the last 200 characters of its stderr with the line breaks kept (`_stderr_tail`). cjxl and djxl print their version banner and their progress first and the cause after them, so a file's ERROR line began inside a sentence (`cjxl:  be created. Possibly there is too much tail data.`) or was the banner itself (`cjxl: JPEG XL encoder v0.13.0 … {Clang 22.1.3}`, photo-backup's 19 real JPEGs and a JPEG of the test photos), and the cause went to the next lines of the log, which carry no time and do not start with ERROR — photo-backup reads the lines that do. ExifTool's messages, quoted by their first 200 characters in 16 places, could break the line the same way. Now one line: the lines that say something (not libjxl's banner, progress or speed, `_STDERR_NOISE`), whole, joined by ` | `, the last ones that fit in 400 characters; a line that does not fit keeps its start and its end (`_cut_middle`). `--summary-json` and a serve answer's `error` carry the same text; the recap at the end of a run shortens a long one in the middle, keeping its start and its cause, where it used to cut its end (review of rc4). | encoder, decoder, transcoder, recompressor | Fixed |
| 689 | On Windows a process whose TMP (its TEMP only when TMP is not set at all; an empty TMP is taken) is 261 UTF-16 units long or longer hangs when it starts another program, before that program runs, with nothing on the screen — it stops inside Windows' `GetTempPathW`, the call that hands out the temp folder, which starting a program makes (review of rc4): a run started with such a TMP waited forever on its first `djxl --version` (photo-backup points TMP at its work folder; it keeps it under 240 characters since). It is Windows: Python starting `cmd` hangs the same way (measured 2026-11-22 on build 26300: 260 runs, 261 hangs, a trailing backslash counted; a long TEMP is harmless while TMP is set). Every backend (right after its arguments are read), a serve process and the wizard now stop with exit code 2 and the reason (`_long_temp_problem`). `TEMP_DIR` is not concerned: the toolkit never puts it in a program's environment. | encoder, decoder, transcoder, recompressor, wrapper | Fixed |

## Round-90 — EXIF values, the generated sRGB, files ExifTool could not open (2026-11-21)

Four old ones found on the way through the speed round of plan 261121 (the
ExifTool kept open, the decoder's one rewrite) and its reviews: none changes
pixels; #684 and #685 change bytes of new outputs, #686 and #687 closed ways a
master could lose metadata with an OK.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 684 | The EXIF copied into an output (TIFF → master, master → TIFF, a derivative, the transcoder's JPEG/PNG/JXL) went through ExifTool's PRINTED values (`-tagsfromfile <source> -exif:all`), converted back: `MaxApertureValue` f/2.83 came back f/2.8 (12 of 25 of the owner's photos in the round trip of 2026-11-15), a phone's `FocalLength` 6.62 mm came back 6.6 mm, the APEX shutter and aperture values were rounded. A TIFF never gives `-b -Exif` a block (0 bytes for every TIFF), so this copy WAS the master's EXIF. Now `-exif:all#` (the values) in the five places that copy EXIF, and the MIE container of a `%` path (`_exiftool_source`, #550) keeps the EXIF values too. Measured and proven on real photos 2026-11-21. Existing masters keep the values they hold. | encoder, decoder, transcoder, recompressor | Fixed |
| 685 | The sRGB profile made for the transcoder's `--to-srgb` and the decoder's `--target-icc srgb` carried the moment it was made in its header (bytes 24–35), so two identical outputs made on different days differed. Both use the toolkit's generated sRGB with its fixed date now (`_generated_srgb_icc`, the recompressor's since v2.30.x). The transcoder's cached copy in `TEMP_DIR` is named after its content (`jxl_photo_sRGB_<sha256>.icc`), so the `jxl_photo_sRGB.icc` an older version left is never replaced: replacing it fails when another program holds it open, it is read-only or another account owns it, and `--to-srgb` must never fall back to `-colorspace sRGB` for that (review of the round). | transcoder, decoder | Fixed |
| 686 | ExifTool answers a `-TAG<=FILE` whose file exists but cannot be opened (another program holding it open without sharing: an antivirus, an indexer, a backup agent, for an instant) with `Error opening file` and exit status 0 whenever the same command wrote anything else. The encoder's XMP block and EXIF preloads (`-XMP<=`, `-Exif<=`) could then be missing from a master that reported OK, and so could the decoder's new XMP block file (found by Fable's review, measured with a file held open). Now such an answer is a failed command in every script (`_unread_source_failed`, at every entry point), and the decoder reads its own `jxlphoto-src` marker back after its one TIFF write. | encoder, decoder, recompressor, transcoder | Fixed |
| 687 | A `%` in the temp folder (`TEMP_DIR`, or the system's TEMP/TMP when it is unset — photo-backup points those at its work folder): ExifTool reads a `%` in the name of a file it writes (`-o`) or reads a tag from (`<=`) as a format code. The encoder's extraction of a TIFF's XMP block silently gave nothing, and the master kept only the XMP fields ExifTool can write (SilverFast's LSI settings dropped); a `%` source path failed (its container could not be written). Such a temp folder is now refused at the start of every run and serve process, with what to change (`_percent_temp_problem`; the owner's call). | encoder, decoder, recompressor, transcoder | Fixed |

## Round-89 — the review before v2.30.2 (2026-11-15)

v2.30.2 went back to draft an hour after its release for an independent review
of rounds 86–88: the fallbacks of every decode moved into memory, the delete
gates, the master assembled in one pass, the planning stubs, `_source_tags`,
`_run_to_memory`, the decoder's preview page, hostile paths. One bug, in two
places; it was in v2.30.2-rc2 (a test release), and v2.30.2 is published with
the fix. Every other file decodes as in rc2 (side by side with rc2, A/B on real
files).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 683 | **A JXL that djxl writes no PAM for lost the PNG route** (since v2.30.2-rc2): djxl writes no PAM for 32-bit float samples (`JxlDecoderSetImageOutBitDepth failed`, to stdout or to a file) while its PNG writer takes them. #673 and #674 kept the PNG route for a PAM they cannot carry (12-bit) but raised when there was no PAM at all: the recompressor's `--verify-roundtrip` failed on every float source (its check before a `--delete-skipped` delete kept the source), and a plain recompression of a float file whose colour is an ICC profile failed with "djxl: …" — v2.30.1 did all three | `jxl_photo_common.py`, `jxl_recompressor.py` | ✅ Fixed — `_decode_jxl_for_verify` and `_recompress_encode`'s profile probe decode to the PNG, as before #673/#674, when djxl returns no PAM; only that decode's own failure raises (the gates still fail closed). `tests/test_float_samples_png_route.py` (real codecs; 7 of 8 failed before, all pass on v2.30.1) |

## Round-88 — the decoder's empty clean-ups (2026-11-15)

Measured while preparing v2.30.2 (each process's own write counter, one 45 MP
photo): the decoder still wrote the whole TIFF once per ExifTool command, six
times, and two of those commands had nothing left to do since #681. ExifTool
writes a whole temporary copy of a TIFF even for a command that changes
nothing ("0 image files updated": 241 MB written, 0.7 s). Proven on the owner's
real photos (25 real masters and 25 lossless round trips, old and new decoders
byte for byte the same; the lossless TIFFs pixel for pixel the originals) and
on the fixtures (93 TIFFs, default and `--basic`).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 682 | **The decoder rewrote every single-page TIFF twice for nothing** (since v2.30.2-rc2): `copy_metadata` kept its two `-ifd1:` clean-ups (`Software`, `ImageDescription` on the JPEG preview page) after #681 stopped writing those tags, and ExifTool writes a whole temporary copy of a TIFF for a command that changes nothing — 2 × 241 MB and 1.4 s per 45 MP TIFF | decoder | ✅ Fixed — the two commands are gone (and `copy_metadata`'s `is_multipage`, which only chose whether they ran); every page is still written with `metadata=None, software=''`; TIFFs byte for byte the same; `test_682_the_decoder_runs_no_empty_ifd1_cleanup` (failed before) |

## Round-87 — what each step writes and reads on disk (2026-11-14)

An audit after #671 (the Fable, `AI_tools/261114_Fable_review_io-optimizations.md`)
measured, per process, every byte each step of the four scripts writes and
reads for a 45 MP master. The largest cost was not the disk but djxl writing
16-bit PNGs (8.6 s of libpng deflate against 0.4 s for the same decode as a
PAM); a master was written 7 times before it left staging; exiftool read the
whole JXL to answer a planning question. One correctness bug was found on the
way (#672). Every output of the changed paths was compared byte for byte with
the code before, on real files (the clock frozen). #677–#678 were set aside
for two proposals not done (a process fed and read at once without a thread).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 672 | **A grey derivative JPEG kept the master's `jxlphoto-src`/`srcsum` and got no `jxlphoto-derived`** (the IR page of a film scan, resized to JPEG): the ImageMagick route gave a grey image no profile step, so ImageMagick kept the EXIF and XMP of djxl's PNG; the master's XMP (SilverFast's mask list, 109 KB) does not fit a JPEG's 64 KB APP1 segment, ImageMagick wrote it broken, and every later exiftool write was ignored. The log said OK; the next run refused the file as "not a derivative of this run" and exited 1. No delete followed (#600 keeps the JXL of any JXL → JPEG) | `jxl_jpeg_transcoder.py` | ✅ Fixed — grey gets `+profile "!icc,*"` (its ICC stays, the codec's EXIF/XMP go); the metadata is copied from the master as for RGB. A grey PNG was right before and now gets exactly what an RGB one gets. `tests/test_grey_derivative_markers.py` (real codecs; the JPEG case failed before) |
| 673 | **The round-trip check before a delete wrote a 16-bit PNG per page and read it back** (`_decode_jxl_for_verify`: the encoder's delete gate, the adopt scan, the recompressor's `--verify-roundtrip`): 236 MB and 8.7 s for a 45 MP page, most of a deleting run | `jxl_photo_common.py` | ✅ Fixed — a PAM on stdout read into memory (`_run_to_memory`) turned into the same array (`_pam_array`, `_pam_header` shared with the thumbnail); a 12-bit file keeps the PNG. The same arrays on 19 + 117 real masters. `tests/test_decode_in_memory.py` (failed before) |
| 674 | **A plain recompression of a source whose colour is an ICC profile decoded it to a PNG only to read djxl's two profile probes** (`_recompress_encode`): in two of the three outcomes the PNG was never opened | `jxl_recompressor.py` | ✅ Fixed — the probe decode goes to memory; the PNG is decoded only for the "skip" route that encodes it. 99 of 99 plain recompressions byte for byte the same. `tests/test_decode_in_memory.py` (failed before) |
| 675 | **The encoder wrote each master 7 times after cjxl**: each exiftool write command rewrote the whole file (48 MB to append 8 KB), then `reorder_jxl_boxes`, then the Explorer thumbnail box — 337 MB for a 48 MB master, on the staging disk | `jxl_photo_common.py`, `jxl_tiff_encoder.py` | ✅ Fixed — the same commands run on a stub (`_write_metadata_stub`; argfiles copied, never edited), and `_assemble_from_stub` writes the master once in the box order of `reorder_jxl_boxes` (`_ordered_box_parts`, one copy of the rule) with the thumbnail box; any failure falls back to the old steps on the untouched file. 80 real masters byte for byte the same. `tests/test_master_assembly.py` (failed before) |
| 676 | **Planning read every JXL in full** (`_exiftool_batch`): exiftool reads the whole file to answer any question, so SYNC PHOTOS and an up-to-date JPG MOBILE read 86 GB for one year of masters before their first file | `jxl_photo_common.py` | ✅ Fixed — a metadata stub per JXL (every box but the thumbnail, the codestream cut to its first bytes), the answers mapped back; anything less than a clean answer for every stub reads the chunk from the files as before. The ten batch readers answer the same on 99 real masters. `tests/test_planning_stubs.py` (failed before) |
| 679 | **The JPEG archive's delete gate rebuilt the whole JPEG into a temp file to hash it** (`_jxl_reconstructs_to`, `_jxl_reconstruct_md5`) | `jxl_jpeg_transcoder.py` | ✅ Fixed — `djxl --reconstruct_jpeg x.jxl - --output_format=jpeg` into memory (`_jxl_rebuilt_jpeg`); djxl 0.12 and 0.13 give the same bytes; every case that cannot run still fails closed. `tests/test_decode_in_memory.py` (failed before) |
| 680 | **Every derivative decoded its master to a 16-bit PNG in the temp folder** (the transcoder's resized JPEG, the recompressor's sRGB or resized JXL): 232 MB and 8.6 s of libpng deflate for a 45 MP master, more than half of a JPG MOBILE file; and its master's tags were read by up to four exiftool processes | `jxl_photo_common.py`, `jxl_jpeg_transcoder.py`, `jxl_recompressor.py` | ✅ Fixed — a PAM in memory, ImageMagick reading raw samples, for an RGB/RGBA master with its ICC in XMP, decoded in its own space, whose PAM has the depth the PNG would have had (djxl writes a PAM at the file's depth whatever `--bits_per_sample` says); a JPEG gets the master's EXIF resolution (`_jfif_density_args`); everything else keeps the PNG. The master's tags in one cached read (`_source_tags`, `_resized_dimension_lines` shared). 465 outputs byte for byte the same; JPG MOBILE 137 → 91 s. `tests/test_derivative_decode_in_memory.py` (failed before) |
| 681 | **The decoder wrote 2.49 GB for a 251 MB TIFF**: djxl's 16-bit PNG, the preview rebuild (the TIFF read back, compressed again, copied over), two exiftool commands rewriting the whole TIFF to delete the tags tifffile put on the preview page | `jxl_tiff_decoder.py` | ✅ Fixed — the pixels from a PAM in memory (roundtrip/none modes; basic, an ICC blob and 12-bit keep the PNG); the preview written as page 1 by the first writer (`_jpeg_preview_array`; `add_jpeg_preview` removed) without tifffile's default tags. 90 TIFFs byte for byte the same; 72 → 37 s on 19 masters. `tests/test_decoder_in_memory.py` (failed before) |

## Round-86 — the Explorer thumbnail's decode in memory (2026-11-14)

A rebuild of masters ran at 7 files a minute instead of 34: the SATA SSD that
holds `TEMP_DIR` and the staging folder had slowed down to about 45 MB/s, and
every output's Explorer thumbnail wrote its whole decoded image there first.
The masters and the thumbnails were right; the decode was only an
intermediate and never needed the disk.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 671 | **The Explorer thumbnail wrote each output's whole decoded image to the temp folder** (since v2.16.0): djxl decoded the full image to `thumb.pam` (272 MB for a 45 MP 16-bit page) and ImageMagick read it back, once per output that gets a thumbnail (every output when jxl-thumb is installed). With `TEMP_DIR` on a SATA SSD writing at about 45 MB/s, six thumbnails took 262 s and a rebuild of masters ran at 7 files a minute instead of 34; on any SSD it cost about 270 MB of writes per photo | `jxl_photo_common.py` (the encoder, the recompressor) | ✅ Fixed — djxl writes the PAM to stdout, read into memory (`_run_to_memory`: no reader thread, a timeout that holds), and ImageMagick reads the samples raw from stdin (`_pam_raw_input`; it copies a PAM, PNG or MIFF given on stdin to a temp file first, raw samples it does not); a 12-bit PAM still goes through the file. The same thumbnails byte for byte on 114 real files; six thumbnails on that SSD 262.5 s → 7.4 s. `tests/test_thumbnail_in_memory.py` (real codecs; failed before) |

## Round-85 — libjxl 0.13: JPEG archives and alpha channels (2026-11-14)

libjxl 0.13.0 came out and was tested against the toolkit before use (the old
and new cjxl/djxl side by side, plus 0.11.2): masters, the distance floor,
memory, sizes and quality are unchanged; two new cjxl defaults changed what
the toolkit writes — one in the JPEG archives (#669), one caught by the
real-photo battery run with 0.13 (#670).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 669 | **With cjxl 0.13, the lossless archive of a 4:4:4 or gray JPEG was not rebuilt bit for bit by djxl 0.12 or 0.11** (every toolkit version, once run with cjxl 0.13, out on 2026-11-12): cjxl 0.13 marks such an archive for LF smoothing by default, and the older djxl apply that smoothing when they rebuild the JPEG too (libjxl #4931, fixed in 0.13) — 15 of the 76 JPEG fixtures came back with other bytes (pixels 1–3 levels off in up to 21% of the samples), one not at all. djxl 0.13 rebuilt all of them, so nothing was lost and the delete gate (which proves the rebuild with the installed djxl) stayed right; but an archive is meant to be rebuilt by any djxl, the Windows program carried 0.12, and 345 of the owner's 346 JPEGs waiting in `JPG_only` are 4:4:4 | `jxl_jpeg_transcoder.py` | ✅ Fixed — with cjxl 0.13 or newer the transcoder passes `--jpeg_reconstruction_lfs=0` on both paths that write a jbrd archive (`_jpeg_archive_flags`): same size, rebuilt bit for bit by djxl 0.11.2, 0.12.0 and 0.13.0 (76/76), shown as the 0.12 archives always were. `tests/test_jpeg_archive_any_djxl.py` (real codecs; failed before) |
| 670 | **With cjxl 0.13, a lossy encode dropped an alpha channel with nothing in it** (every sample opaque; libjxl #4981, `--strip_alpha`): the real-photo battery's lossy round trip of a 16-bit RGBA scan (a Luminar export with an unassociated, all-opaque alpha) came back as a 3-channel TIFF. No pixel of the picture changed, but the master no longer matched its TIFF's structure; a 4th channel of an RGB+IR scan reaches cjxl as alpha too. Lossless encodes kept it | `jxl_photo_common.py`, the encoder, the recompressor, the transcoder | ✅ Fixed — with cjxl 0.13 or newer every lossy pixel encode passes `--strip_alpha=0` (`_keep_alpha_flags`, next to the existing `--keep_invisible=1`), as cjxl 0.12 behaved. `tests/test_alpha_kept_with_cjxl_013.py` (the three scripts, real codecs; failed before) |

## Round-84 — the independent review of v2.30.0 (2026-11-13)

An independent review of v2.30.0 (a separate session) compared the wizard's
plan of each manifest row with the scripts' own dry runs on 1 058 cases,
measured the file count and the collision check on 80 000 files and broke the
new code on purpose to see which tests notice. Nothing deleted or damaged a
file: the collision that went unseen (#663) needs a resize, a rename and a
JPEG archive in one manifest, and its derivative never deletes a source. The
review's other items were tests (the transcoder's side of #652, the History
codec of the transcoder's three writers, the #660 anchor in the encoder and
the recompressor, the recovery route of an auto run with `--decode`) and two
texts.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 663 | **A JXL → JPEG/PNG manifest with a resize (or sharpening) and a rename: the collision check missed two rows writing one JPEG.** The check asked the transcoder with a command line of its own (input, output, mode, conversion, format, rename) that left the resize out, and the transcoder read "is this a derivative?" from the settings `main()` fills from the flags — so a JPEG archive (jbrd) kept its own name in the plan while the run re-encodes it, resized, under the renamed one. Row A's `IMG_ProPhoto_001.jxl` (an archive) and row B's `IMG_sRGB_001.jxl` both became `IMG_sRGB_001.jpg`: the second was skipped as existing, its photo left without a JPEG, "0 errors". Also in v2.30.0_beta1's own copy of the rules | `jxl_photo.py`, `jxl_jpeg_transcoder.py` | ✅ Fixed — the plan of a run is its own argv (`build_child_cmd(..., quiet=True)`, parsed by the script: `_child_plan_args`), and the transcoder decides a derivative from the flags (`_derivative_requested`). `tests/test_plan_is_the_run.py` (the review's case; 19 rows against the scripts' real dry runs; failed before) |
| 664 | **The wizard's "Output folder name" (`--output-name`, modes 1/3 of a lossy conversion) and the expert flags that move outputs or pick the files reached the run but not the wizard's plan**: an expert `--export-jxl-folder`, `--export-jpeg-folder`, `--export-subfolder`, `--exclude-folders` or `--output-name`. The collision check placed the outputs in the setting's folder, and the delete preview counted the files of the wizard's subfolder and exclusion. Only `--mode` was refused there | `jxl_photo.py` | ✅ Fixed — as #663: every flag of the run, the expert flags included, reaches the plan, and the marker, folders and exclusion of that same parse are the script's settings during the walk (`_child_plan_globals`). `tests/test_plan_is_the_run.py` (failed before) |
| 665 | **The wizard's file count and collision check of a JPEG ↔ JXL run were 1.7 to 7 times slower than in v2.30.0_beta1** (v2.30.0): the transcoder's finders resolved every file's real path (two file opens each on Windows: three quarters of a 40 000-file count), a JPEG walk asked `relative_to` per file whether it sat in the transcoder's own output folders, the count placed every file's output in every mode, and the check placed each output two or three times with `main()`'s routing redone per file. 80 000 files on an SSD, JXL → JPEG: count 9.0 s → 2.4 s (mode 2), check 14.6 s → 3.6 s (mode 2) and 26.0 s → 9.9 s (mode 6); beta1 4.8 s and 8.8 s | `jxl_jpeg_transcoder.py`, `jxl_photo.py` | ✅ Fixed — one lstat per file and one real path per folder (`_iter_by_ext`); the root's own parts cut off directly (`_is_tool_output_path`); the count places files only in modes 6/7, the only ones that leave a file out; the check asks `_planned_pairs`: routed once per run, each output placed once. The same file lists. `tests/test_plan_is_the_run.py` (counted calls; failed before) |
| 666 | **A manifest row with a FILE as its Source, mode 2 and an empty Destination always failed**: the manifest loader puts the file itself in an empty Destination (#657), and the wizard sent it as the output folder in mode 2 as well, so each script read it as a folder named after the file — "1 errors", nothing written (the recompressor: `[WinError 183]`) | `jxl_photo.py` | ✅ Fixed — the file is not sent as the output in mode 2 either (`_dest_is_source_file`): the row writes where that script's mode 2 puts a single file (the TIFF encoder and the recompressor: `converted_jxl\` next to it; the decoder and the JPEG transcoder: next to it), which is where the check placed it. `tests/test_plan_is_the_run.py` (real runs of the four scripts; failed before) |
| 667 | **#656's other half: the delete preview counted 1 for a single JXL in modes 6/7 of the decoder, and for a single file inside an export folder of the transcoder**, which both refuse a file in those modes (exit 2) | `jxl_tiff_decoder.py`, `jxl_jpeg_transcoder.py` | ✅ Fixed — their `_planned_sources` take nothing from a file in modes 6/7, like the encoder's. `tests/test_plan_is_the_run.py` (failed before) |
| 668 | **The decoder read the libjxl version for each output's History inside its workers** (v2.30.0): its version check ran `djxl --version` itself rather than through the per-run cache the History entry reads, so the first entry asked djxl again inside a worker — a probe that timed out there (10 s) would have left the whole run's History without "with libjxl" | `jxl_tiff_decoder.py` | ✅ Fixed — the check reads `_tool_version` (one probe, before the workers), like the encoder's. `test_the_decoder_probes_djxl_once_and_the_history_reads_that` (failed before) |

## Round-83 — where each output goes: the wizard asks the scripts (2026-11-13)

The wizard's file count and its manifest collision check stopped computing
destinations themselves (refactor C1): they ask each script which files a run
takes and where each output goes. Comparing the old and the new answers on
hostile trees (`tools/verdicts.py`, 8340 cases) found #655–#659, where the
wizard's copy disagreed with what the scripts do — the owner chose the
scripts' answer for all five — and #660, a bug in two scripts themselves.
#661 and #662 came from checking `--help` with its output in a file. All need
an unusual setup; nothing was deleted or damaged.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 655 | **The delete preview of a JPEG → JXL run counted the JPEGs inside the transcoder's own output folders** (`recovered_jpeg`, `jpeg_recovered`, `converted`): a recursive run skips them (they are its own recovered files), but the count walked every JPEG — 4 announced for a run that touches 1. The collision check already skipped them | `jxl_photo.py` | ✅ Fixed — the count asks the transcoder (`_planned_sources`). `tests/test_where_outputs_go.py` (failed before) |
| 656 | **The delete preview counted 1 for a single file in modes 6/7 that the run takes nothing from**: the encoder's finders find nothing in a file, and the transcoder leaves out a file outside the export marker (and refuses a single file in those modes) | `jxl_photo.py` | ✅ Fixed — the count asks the script; a file of another format still counts 0. `tests/test_where_outputs_go.py` (failed before) |
| 657 | **A manifest row whose Source is a file, in mode 0 with an empty Destination, was checked as writing into a folder named after the file**: the manifest loader puts the file itself in an empty Destination cell, and the collision check took it as the output folder. A same-named output written into the file's folder by another row went unseen, and so did a JXL → JXL row on that file next to a row on its folder (the file recompressed twice, by two runs) | `jxl_photo.py` | ✅ Fixed — the script answers where the file's output goes (its own folder); the output → Source check now warns about the second case. `tests/test_where_outputs_go.py` (failed before) |
| 658 | **A rename left in an old preset was applied by the collision check to directions that never rename** (TIFF → JXL, JXL → TIFF, JPEG → JXL): the scripts get `--rename-from` only for JXL → JXL and the lossy JXL → JPEG/PNG of a manifest, so the check could refuse a manifest over a collision that does not exist | `jxl_photo.py` | ✅ Fixed — the check hands the script the rename only where the run gets it (`_rename_reaches_child`, the rule of `build_child_cmd`). `tests/test_where_outputs_go.py` (failed before) |
| 659 | **A manifest row with a file of another format as its Source (a TIFF in a JXL → JXL manifest) was checked as if it wrote an output**: the recompressor refuses such a file and writes nothing, so a collision reported for it refused the manifest for nothing | `jxl_photo.py` | ✅ Fixed — the script's answer counts (the recompressor refuses the file; the transcoder routes it by its extension). `tests/test_where_outputs_go.py` (failed before) |
| 660 | **The decoder and the transcoder anchored the export marker of modes 6/7 on the OUTPUT folder when one was given**: a manifest row with an explicit Destination (or the command line) and a folder like `Lightroom_Export` above the library sent the outputs to `Lightroom_Export/16B_TIFF/<the library's path>/...` instead of next to the library's own `_EXPORT` (#601's rule, which the encoder and the recompressor kept). With the Destination equal to the Source — what a manifest row normally has — the place was right | `jxl_tiff_decoder.py`, `jxl_jpeg_transcoder.py` | ✅ Fixed — `_planned_output` anchors modes 6/7 on the input in both. `tests/test_where_outputs_go.py` (real dry runs, hostile folder; failed before) |
| 661 | **A script run with its output in a file or a pipe ended in a traceback when `--help`, a command-line error or one of the transcoder's early messages held a character outside the Windows code page**: until the log starts, Python writes such output in the code page (cp1252 here), and argparse and the transcoder's first checks print before that — a Japanese folder name in a setting shown by `--help`, or a missing input path with Japanese in it ("input path does not exist"), raised `UnicodeEncodeError`; the wizard reads its scripts through a pipe. The em dash of every help came out as a cp1252 byte | all four backends | ✅ Fixed — stdout and stderr are UTF-8 from the first line of `main()` (`_utf8_console`, as `setup_logger` already did for stdout). `tests/test_utf8_before_argparse.py` (output in files, `PYTHONIOENCODING` removed; failed before) |
| 662 | **The transcoder's `--help` raised `TypeError` when the `EXPORT_JPEG_FOLDER` setting held a `%`** (a folder named like `100%off`): its help text shows the setting's value, and argparse formats help texts with `%` | `jxl_jpeg_transcoder.py` | ✅ Fixed — the value reaches the help with `%` doubled; it is the only help that shows a setting. `test_help_showing_a_setting_with_percent_does_not_crash` (failed before) |

## Round-82 — the review of the Python refactor (2026-11-13)

The independent review of the refactor (v2.30.0: the shared exiftool
process, the batch-reader engine, the wizard asking the scripts which files a
run takes) found #652 and #653; #654 is older and was found while closing the
refactor. The review's other items were tests, comments and a log line, with
no number. Nothing here deleted or damaged a file.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 652 | **The wizard's file count for a JXL → JXL run in modes 6/7 read every JXL's markers with exiftool, at each redraw of the review, with nothing on screen** (never released): the count started asking the recompressor which files a run takes (`_planned_sources`), whose default reads the `jxlphoto-derived` markers to leave the derivatives out (#602) — one exiftool batch over every JXL below the export marker each time the review screen or the delete preview is drawn, with the child's log silenced. Measured: 10.7 s for 2 000 small JXLs on an SSD (v2.29.1: no exiftool, under 1 s); minutes on a hard disk with thousands of masters | `jxl_photo.py` | ✅ Fixed — the count asks with `read_markers=False`, as v2.29.1 counted (derivatives included, no exiftool). `tests/test_count_reads_no_markers.py` (failed before) |
| 653 | **The encoder's worker memory cap under-budgeted 16-bit pages of four channels (RGB+IR film scans, RGBA)**: the Python side of an encode was budgeted at 19 bytes per pixel whatever the channel count; measured, such a page peaks at about 22.8 B/px with the compressed temp PNG of v2.29.1 and 24.1 B/px with the uncompressed one of v2.30.0. Near the machine's memory limit, one worker too many could start | `jxl_tiff_encoder.py` | ✅ Fixed — `_python_bytes_per_pixel(channels)`: 19 × channels / 3, rounded up (19 for RGB, 26 for four channels), from the largest channel count among the run's pages (`_PAGE_CHANNELS`). `test_eb_cap_budgets_a_four_channel_page_higher` (failed before) |
| 654 | **The lossless JPEG → JXL turned a PNG named `.jpg` into a lossy JXL and logged it as OK**: cjxl reads a file by its content, so such a PNG was encoded from its pixels at cjxl's own default distance by the path that promises a reversible archive. Without metadata the result was a bare codestream, which failed the integrity check by chance; with EXIF or XMP it passed, got a `checksums.md5` line, provenance markers and a History entry — and a failure writing those was swallowed at DEBUG. Nothing was deleted: the delete gate keeps a JPEG whose JXL has no jbrd box | `jxl_jpeg_transcoder.py` | ✅ Fixed — a JXL without a jbrd box from the lossless transcode is an error for the file: the output is removed, the source kept, and the message names `--force-convert` (the mirror of the decode side's jbrd rule). The path writes no XMP any more. `tests/test_lossless_transcode_needs_jbrd.py` (real cjxl and exiftool, hostile folder; failed before) |

## Round-81 — the Python refactor (2026-11-13)

Found while restructuring the code of the four backends and the wizard
(v2.29.1): each is fixed with its own regression test before the restructuring
moves the code around.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 648 | **The recompressor kept a previous run's export marker and folders when it ran twice in one process**: `--export-marker`, `--export-subfolder` and `--export-jxl-folder` are assigned only when given, and the three were missing from the per-run reset (`_RUN_DEFAULTS`), so a second `main()` in the same process (the test suite, a script driving another one in-process) kept the first run's values. The wizard, the presets and the Windows program run every backend as a process of its own, so no real run was affected | `jxl_recompressor.py` | ✅ Fixed — the three are in `_RUN_DEFAULTS`; `tests/test_run_reset_coverage.py` reads every `main()`/`cmd_*` of the four backends and fails on a global a flag sets without a reset |
| 649 | **On the plain screen, "sair" at "Run this job? [Y/n]" ran the job**: the plain renderer read any answer not starting with `n` as YES on a question whose default is yes, and `confirm()` read `sim` as NO; the Rich renderer asked again on `yes` and `sim`. A typo or an answer in Portuguese could start a run nobody meant (deleting still needed the typed HHMM token) | `jxl_photo.py` | ✅ Fixed — one reading for both screens (`_yes_no`): `y`/`yes`/`s`/`sim`, `n`/`no`/`nao`/`não`, Enter = the default, anything else asks again; Rich keeps its own screen (`_YesNoConfirm`). `tests/test_yes_no_answers.py` (28 of its cases failed before) |
| 650 | **Two of the transcoder's lossy delete gates skipped an unpaired result in silence**: in `cmd_convert` and in the auto mode's convert gate (`_process_file_group`), a result whose path matched no planned pair was skipped with a bare `continue`: nothing was deleted (fail-closed), but no `KEEP` line was written and nothing was counted, while the transcode gate (`process_group_transcode`) logged and counted the same case | `jxl_jpeg_transcoder.py` | ✅ Fixed — both log `KEEP (final output missing)` and count it, like the transcode gate. `tests/test_delete_gate_unpaired_result.py` (both routes failed before) |
| 651 | **The scripts' DEBUG lines were written nowhere**: each `setup_logger` gave the file handler the DEBUG level but left the logger itself at INFO, which drops a record before any handler sees it; the 57 `logger.debug` lines of the four scripts (why a delete gate kept a source, which ICC profile was used, why an adopt stamp was skipped) never reached the log file. The decoder's handlers had no level of their own | all four backends | ✅ Fixed — the logger is at DEBUG, the file handler at DEBUG, the console handler at INFO (the console and what the wizard reads are unchanged). `tests/test_debug_lines_reach_the_log_file.py` (all four failed before) |

## Round-80 — what the sweep left to decide (2026-11-11)

The smaller findings of round 79's sweep, decided by the owner ("fix them
all"), plus one the new tests found on the way (#647: their folder was named
`100%off`). Regression tests: `tests/test_sweep_fixes_261111.py` (real cjxl,
djxl, exiftool and ImageMagick; folders named with Japanese, brackets, a
space, parentheses, with and without `%`). The real-photo battery's own folder
is now named `… 100%off %d`, and it checks #642–#646 on the real files.
Nothing here deleted or damaged a file.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 642 | **A derivative run made a copy of a camera TIFF's own thumbnail page**: NX Studio and Fuji Hyper Utility write a 160 px thumbnail as a second page WITHOUT the reduced-image flag (NX Studio: no SubfileType at all; Hyper Utility: SubfileType 2 on both pages), so the encoder archives it as a page like any other (`<name>_page1.jxl`) — and a resize/sharpen/colour run then made a JXL copy and a JPEG of it beside the photo's | `jxl_recompressor.py`, `jxl_jpeg_transcoder.py` | ✅ Fixed — `_is_camera_thumbnail_page` (parity-pinned): a page other than the first (`jxlphoto-page:N`, N > 0) at most 160 px on its long side gets no derivative, like the flagged thumbnail pages of #552/#555 (the transcoder's marker batch also reads the size). The master is unchanged: both pages are archived and the decoder writes the TIFF back whole; a plain recompression or decode still includes the page |
| 643 | **The Photoshop image resources of a TIFF (tag 34377) were never carried, and an IPTC block that lives only inside them did not reach the XMP**: the tag was on the encoder's skip list since the private tags were introduced, so a round trip dropped it without a word (the same shape as the IPTC block before #640); and `_has_iptc` looked at tag 33723 alone, so the capture date and keywords of a TIFF that keeps its IPTC inside the block (Sony's Edit) were not filled into the master's XMP | `jxl_tiff_encoder.py` | ✅ Fixed — the block follows the IPTC block's rule: 4 KB or less (most scanner programs write a 28-byte caption digest) rides in a `jxlphoto-tifftag:34377` token and comes back byte for byte; a larger one (a Lightroom or Photoshop TIFF: a preview, print settings) is left out, counted in one line at the end of the run, with a warning that names a file whose block holds saved paths. Judged apart from the program's own tags, and never a reason to keep the TIFF (the #620 decision stands). `_iptc_stream` reads the IIM from tag 33723 or from resource 0x0404, for both routes of the IPTC → XMP fill (a `%` path goes through `_iptc_only_source`) |
| 644 | **The padding Windows Photos reserves in a TIFF became a 4 KB marker**: tag 59932 is 2 060 zero bytes kept for edits in place, and the encoder carried it as a `jxlphoto-tifftag` like a scanner's private tag (4 120 hex characters in every such master, and in its copies) | `jxl_tiff_encoder.py` | ✅ Fixed — 59932 (and 59933, OffsetSchema, an offset) are in `_PRIVATE_TAG_SKIP`. Masters written before keep the token; the decoder still writes it back |
| 645 | **A lossy JXL and a JPEG/PNG made from an Ultra HDR JPEG kept the XMP that announces a gain map they do not hold**: `hdrgm:Version` and the container directory (`Item:Semantic="GainMap"`, `Item:Length`) came along with the rest of the XMP, describing a second image that is not in the file | `jxl_jpeg_transcoder.py` | ✅ Fixed — `_copy_metadata` (every output of the convert path, both directions) removes `XMP-hdrgm:all` and `XMP-GContainer:all` in the call that copies the metadata. The lossless archive is untouched: it holds the JPEG as it is |
| 646 | **The `jxlphoto-tifftag` markers rode along into every JPEG and PNG**: only a JXL → TIFF decode reads them, and they are the IPTC block, the Photoshop block and a scanner's private tags in hex — up to 8 KB each in a file meant to be light (and a JPEG's XMP segment holds 64 KB at most) | `jxl_jpeg_transcoder.py` | ✅ Fixed — `_copy_metadata` strips them from a JPEG/PNG decoded from a JXL, and `_derivative_metadata_args` from a resized, sharpened or colour-converted one, like the `jxlphoto-iccprofile` token. A JXL copy made by the recompressor keeps them: it can still be decoded to a TIFF |
| 647 | **A `%d`, `%o` or `%x` in the destination folder's name made every resized, sharpened or colour-converted JPEG/PNG fail**: ImageMagick formats the name it WRITES like printf (the scene number), so a folder named `100%off` became `1000ff` and the run ended, per file, in `magick: … No such file or directory`. The same held for the Explorer thumbnail and the float-decode intermediates when the temp folder had such a name (the thumbnail was skipped with a warning). Found by this round's own tests; the battery's folder ended in `100%`, which is not a format | all four backends | ✅ Fixed — `_magick_out_path` (parity-pinned) doubles the `%` in every path ImageMagick writes: the transcoder's output, the Explorer thumbnail (encoder, recompressor) and the converted PNG (decoder, recompressor). Inputs are not formatted and are passed as they are |

## Round-79 — real files the fixtures did not have (2026-11-11)

A read-only sweep of the owner's photo disk (the headers of 313 000 JPEGs,
17 000 TIFFs and 2 000 PNGs) picked one real file per structure the test
fixtures lacked and ran the four scripts on copies. Regression tests:
`tests/test_gain_map_delete_gate.py` (real cjxl, djxl and exiftool; synthetic
two-image JPEGs in a folder named with Japanese, brackets, a space, `%` and
parentheses; the owner's files when present) and three more cases in
`tests/test_lossy_jpeg_malformed_metadata.py`. The real-photo battery gained
the files and a check for #641.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 641 | **A lossy JPEG → JXL (`--force-convert --from-jpeg`, distance above 0) with `--delete-source` deleted a JPEG whose HDR gain map was not in the JXL**: an Ultra HDR JPEG (Android), an ISO 21496-1 one or Apple's is a standard picture followed by a second, smaller image that an HDR screen uses; cjxl encodes the first image of the file and nothing else, so the JXL held the standard picture only, nothing said so, and the delete gate (marker + structural check) let the JPEG go — measured on copies of a Xiaomi 17T Pro JPEG: 459 KB of gain map gone. It took a lossy conversion of phone JPEGs together with `--delete-source`; the lossless transcode (the default for JPEGs) keeps the whole file, bit for bit. Same family as #620 (never delete what the output does not hold) | `jxl_jpeg_transcoder.py` | ✅ Fixed — `_jpeg_gain_map` reads the APP1/APP2 segments of the first image for the marks of a gain map (the `hdrgm` namespace, the ISO 21496-1 segment, Apple's auxiliary type; the rest of the file only when an MPF index announces more images), with no exiftool run. A converted JPEG that has one gets a warning (`HDR gain map not carried`) and both lossy delete gates keep it (`_gain_map_keep_reason`), on the first run and on a later `--delete-skipped` one; a JPEG that cannot be read for the check is kept too. A camera's MPO (preview images) is not a gain map and is deleted as before; an output with a `jbrd` box holds the whole JPEG and is not judged. Carrying the gain map into a lossy JXL (libjxl's `jhgm` box) is not done: cjxl and djxl have no option for it. Documented in `behavior_and_limitations.md` |

## Round-78 — the 261111 plan (2026-11-11)

Plan: `AI_tools/261111_Claude_plan_sync-same-bytes-and-lossy-jpeg-metadata.md`
(local). Part B (item S5 of the 261110 review): regression tests
`tests/test_lossy_jpeg_malformed_metadata.py` (real cjxl and exiftool, a folder
named with Japanese, brackets, a space, `%` and parentheses; the owner's two
files when present). Nothing was ever deleted: the file was an error and the
source stayed. Part A (item 2.3 of the 261110 review): `tests/test_sync_same_bytes.py`
(real cjxl and exiftool, the same kind of hostile folder). Part D (A4): `tests/test_iptc_to_xmp.py`.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 638 | **`--sync` (and the encoder's default smart sync) re-encoded a TIFF that was newer than its JXL but had the SAME BYTES**: a TIFF restored from a backup has a new date and the old content, and the date rule alone reconverted it; with a larger distance than the master's, that replaced a good master by a worse one (measured: a lossless 247 181 B master became 9 301 B). The master already carries the proof, `jxlphoto-srcsum` (sha256 of the TIFF it came from) | encoder | ✅ FIXED (in smart sync only, `_mark_sync_same_bytes` compares the srcsum of each master whose TIFF is newer with the TIFF as it is now, once per run before the plan is judged; equal = SKIP — `_would_skip`, `convert_one` and `_thumbnail_sync_guard` answer from that set, so a split group is not divided. Nothing is written, the master's date included: review of this fix dropped the plan's "set the master's mtime to the TIFF's", because the recompressor's own sync compares a master's mtime with its derivatives' and would have re-derived every copy; the cost is that each run reads the newer TIFFs again. No srcsum, an unread marker batch or an unreadable TIFF: re-encoded as before. `--overwrite` still remakes a master on purpose. No new flag or setting; `_would_skip` left the shared-helper parity list, the recompressor keeps its own rules) |
| 639 | **A lossy JPEG → JXL (`--force-convert --from-jpeg`, distance above 0) of a JPEG with a malformed EXIF was an error**: cjxl copies the EXIF into the container as a block, and exiftool then refuses every write to it — the metadata copy failed on a broken IFD1 (`Bad IFD1 offset for BitsPerSample`) and the provenance write on maker notes it cannot parse (`Maker notes could not be parsed`). The same family as #631, in the JPEG → JXL direction | transcoder | ✅ FIXED for a broken IFD1: one retry, cjxl again with `-x strip=exif` and the EXIF written fresh from the JPEG, an output that lost all its EXIF is an error (`METADATA PARTIAL`). Review fix, before release: the retry's `-x strip=exif` also drops the EXIF Orientation cjxl keeps in the codestream, so a ROTATED JPEG with a broken IFD1 came out sideways in a JXL viewer (and `--delete-source` deleted the JPEG) — a rotated JPEG (codestream orientation 2–8 on the first encode) is now not retried: error plus `--force-transcode`. Second review: only a first encode PROVEN upright is retried — an orientation that cannot be read is treated like a rotated one. **Unparseable maker notes stay an error by design** (the copy recreates the block and the next write fails again; measured): the message names the cause and `--force-transcode`, which works; nothing is added to the JXL and never `-m` (#571). Documented in `behavior_and_limitations.md`. Completed in v2.27.1 (round 79): exiftool has more than one wording for that failure (`Bad MakerNotes offset for …` on an HTC Desire 626 JPEG, `Overlapping MakerNotes values`) and only `Maker notes could not be parsed` got the way out in its message — any failure that names the maker notes gets it now |
| 640 | **IPTC-only fields, the capture date included, were dropped from the master**: the encoder copied only `-exif:all` and `-xmp:all`, and a JXL has no IPTC box, so a TIFF whose data lived only in the IPTC block (two SilverFast scans: capture date in the IPTC, no EXIF, no XMP) gave a master with no date, and the decoded TIFF had no IPTC. Now the IPTC fields are copied into the XMP where the XMP lacks them (`IPTC_TO_XMP_FILL`, `-wm cg`, nothing into the EXIF) and the block rides in a `jxlphoto-tifftag:33723` marker the decoder writes back byte for byte. Nothing was ever deleted by it: the fields were simply not carried. | encoder | ✅ FIXED (`_fill_xmp_from_iptc`, one exiftool call only for a TIFF whose page 0 has the tag; `_private_tiff_tags` takes the block whatever its declared type, with its own limit, so a large block no longer empties the page's other private tags; a block that is too large or of another TIFF type is left out with a log line, its fields still reach the XMP. A path with a `%` cannot be the `-tagsFromFile` source (#550) and `_exiftool_source`'s MIE dump turns non-Latin IPTC text into `?`, so on such a path the copy reads a small TIFF holding only the IPTC block. Second review: the tests ran only in a folder with a `%`, so the direct route, the one almost every library takes, was never exercised: they now run in both; the battery checks the block of every fixture TIFF that has one — which found that a page with ANOTHER tag too large to carry (Affinity Photo's 230 MB document) lost its IPTC block with the rest: the block is now judged apart in both directions, and such a TIFF still is never deleted) |

## Round-77 — the should-fix list of the v2.26.0 review (2026-11-10)

Items S1–S4 of `AI_tools/261110_Opus_review_open-items-and-orientation.md`
(local). Regression tests: `tests/test_should_fix_261110.py` (real codecs, in
a folder named with Japanese, brackets, a space and `%`): 15 of its 18 checks
fail on v2.26.0. Nothing deleted in either case; both are about what a
delivered file shows or carries.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 636 | **Without `jxlinfo` on PATH, a JXL made from a rotated JPEG still came out turned twice** (JPEG, PNG and TIFF decodes; the recompressor wrote no `jxlphoto-orientation` record): the codestream orientation was read only through `jxlinfo`, and the run merely warned. v2.25.3 and v2.26.0 alike | decoder, transcoder, recompressor | ✅ FIXED (when `jxlinfo` cannot answer, the orientation is read from the codestream header in Python — `_header_orientation`, identical in the three scripts; checked against `jxlinfo` on every JXL the real-photo battery writes) |
| 637 | **`InteropIndex` / `InteropVersion` were lost on every PNG and on JPEGs that went through ImageMagick** (the original-orientation JPEG, resized or sharpened copies): they are exiftool's "unsafe" tags, which `-exif:all` does not copy, and on a path with `%` the metadata container (#550) left them out as well. Before v2.26.0 a PNG got them through djxl's own EXIF chunk (#630 removes it) | transcoder (the `%` container: all four) | ✅ FIXED (copied by name; cleared on an `--icc-profile`/`--to-srgb` output, where they would name the source's colour space; the container is written with `-unsafe`) |

Also, without a number: the transcoder no longer runs exiftool on every JXL
→ JPEG to look for the `jxlphoto-orientation` token — it reads the plain XMP
box first (about 0.2 s per file saved); `tools/ui_tour.py` runs a copy of the
scripts, so the repository's own `manifests/` folder (gitignored, the
owner's files) no longer changes what a screen shows.

## Round-76 — what stayed open after v2.25.3 (2026-11-10)

The should-fix list of the v2.25.3 review, and the suspicion the sweep left
open (D1), plus one failure the real-photo battery found while this round
was planned (#635). Regression tests: `tests/test_open_items_261110.py` and
`tests/test_orientation_261110.py` (real codecs, in a folder named with
Japanese, brackets, a space and `%`). Every one of these ended in an error
for the file, with nothing deleted. The same release makes a JPEG decoded from the JXL of a
rotated JPEG come back in its original orientation (a feature, not a bug:
see [version_history.md](version_history.md)).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 630 | **JXL → PNG failed for a JXL made from a JPEG with EXIF and no XMP** (the usual camera JPEG): `djxl` writes its own copy of the EXIF into the PNG as a `Raw profile type exif` chunk, and exiftool then stops with `IFD0 pointer references previous IFD0 directory`. An error per file, nothing deleted; a PNG that did get written carried two EXIF blocks | transcoder | ✅ FIXED (the chunks `djxl` writes are removed before the metadata is copied from the JXL — one `eXIf`, one XMP; no `-m`) |
| 631 | **JXL → JPEG/PNG failed for a JPEG whose EXIF is malformed** (a broken IFD1, say): the codec carries that EXIF into the output as a block and exiftool cannot rewrite it | transcoder | ✅ FIXED (when the copy fails on a JPEG, the EXIF/XMP the codec wrote is dropped and the copy runs once more from the JXL; a second failure is still the file's error) |
| 632 | **`JXLPHOTO_SETTINGS` naming a file that does not exist ran with the script's own settings and not one line in the log** | encoder, decoder, transcoder, recompressor | ✅ FIXED (a `Script settings overlay:` warning names the path) |
| 633 | **`jxlinfo` was not part of the wrapper's dependency check**, nor of the install steps: without it #622/#623 fall back to the old behaviour behind one log line | jxl_photo, docs | ✅ FIXED (the status bar turns `cjxl/djxl` into a warning when it is missing; README install steps name it) |
| 634 | **XMP `tiff:Orientation` kept the camera's value where #623 reset the EXIF Orientation to 1**: a reader that prefers the XMP would turn the upright pixels again | transcoder, decoder, recompressor | ✅ FIXED (removed in the same step; in the decoder, in the call that runs after the XMP block copy) |
| 635 | **Derivatives and colour conversions failed for a source whose profile is a standard sRGB one** (the profile Windows, most cameras and phones embed): ImageMagick replaces such a profile by an sRGB chunk when it reads or writes a PNG, so `magick could not extract the source ICC profile` (a JXL made from a JPEG: resize, sharpen, `--to-srgb`/`--icc-profile`, the recompressor's derivatives) or `ImageMagick wrote the converted image without its ICC profile` (an sRGB TIFF master: the recompressor's resize, the transcoder's resized PNG) | transcoder, recompressor | ✅ FIXED (the decoded PNG's profile is read from its chunk and assigned explicitly; ImageMagick is told to keep the `iCCP` in the PNGs it writes) |

Also, without a number: one `jxlinfo` run per file (a small cache; the
recompressor asked it up to three times); a flaky test
(`test_r4_single_file_is_replaced_the_moment_it_settles` read a file the
product was replacing at that moment, which on Windows makes the replace
fail); the suite's child output read as UTF-8 in three test files; the
real-photo battery checks rotated JPEGs, layered and 12-bit TIFFs,
float/animated JXLs and a locked output. New, off by default: the decoder's
`--exiftool-ignore-minor` for a JXL whose maker notes exiftool cannot parse
(such a file stays an error; the end of the run now lists it and names the
flag).

## Round-75 — the 261110 bug sweep (2026-11-10)

Found in a read-only sweep of v2.25.2 (`AI_tools/261110_Fable_review_bug-sweep.md`).
Regression tests: `tests/test_bug_sweep_261110.py` (real codecs, in a folder
named with Japanese, brackets, a space and `%`). Most of these close rare
edge cases: a TIFF with layers, a 12-bit TIFF, a float or animated JXL, a
photo shot upright-by-tag, a file open in a viewer while a run replaces it.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 620 | **A TIFF with Photoshop layers (tag 37724), or with a private tag too large to carry, was archived flattened and then deleted by `--delete-source`**: the JXL has no place for layers, and the source TIFF was the only copy | encoder | ✅ FIXED (the JXL is written as before; the TIFF is kept — `KEEP source`, also under `--delete-skipped`, and previewed in a dry run. Tag 34377 alone does not block) |
| 621 | **A 10/12-bit (or 2/4-bit) TIFF was archived unscaled**: its values arrived in a 16-bit (8-bit) array as they were, so the image came back 16× darker, and `--verify-roundtrip` passed because both sides held the same numbers | encoder | ✅ FIXED (refused per file, `Unsupported TIFF bit depth`, like the photometrics it already refuses; the TIFF is kept. A master an earlier version wrote from such a TIFF is never taken as its archive: `--delete-skipped` keeps the TIFF — found in the review of the fix) |
| 622 | **A float, deeper-than-16-bit or animated JXL was deleted after a 16-bit integer / first-frame decode** | decoder, transcoder | ✅ FIXED (`jxlinfo` says what the JXL holds; the source is kept when a decode is not a full copy of it. The transcoder's PNG keeps the frames of an animation, so only float and deeper JXLs are kept there. Without `jxlinfo` the gates behave as before) |
| 623 | **A JXL made from a rotated JPEG came out rotated twice**: the codestream carries the orientation (so `djxl` turns the pixels) and the EXIF Orientation was copied on top | transcoder, decoder, recompressor | ✅ FIXED (the copied EXIF Orientation is set to 1 when the codestream has one — `_orientation_reset_args`, needs `jxlinfo`; the bit-exact JPEG recovery and the TIFF → JXL chain are untouched. XMP `tiff:Orientation` is not reset) |
| 624 | **A failed move out of staging counted as success** (output open in a viewer, say): the summary said `0 errors` and the exit code was 0, with the old file still under the final name | encoder, decoder, transcoder | ✅ FIXED (the file's result is an error, exit code 1, the source is kept; the recompressor already did this) |
| 625 | **The wizard's JXL → JXL job sent `--on-downgrade copy --on-regeneration convert --on-scan copy` over the recompressor's own settings** (and over the overlay) | jxl_photo | ✅ FIXED (the wizard follows `ON_DOWNGRADE`/`ON_REGENERATION`/`ON_SCAN`; only `ask`, a silent skip on its pipe, becomes the wizard's default) |
| 626 | **A preset without `last_effort`/`last_quality`/`last_distance` replayed with `7` / `95` / `0.1`**: completes #538, which fixed the builders but not this path | jxl_photo | ✅ FIXED (absent = the child's own setting; `last_workers` absent = the wrapper's default workers; the "Last job" panel shows what will be used) |
| 627 | **"Script settings" said a change applies to every run**, but a wizard job sends its own workers, effort, JPEG quality, export marker and TIFF → JXL distance | jxl_photo, docs | ✅ FIXED (the text says which values the wizard sends) |
| 628 | **The transcoder's `checksums.md5` message told to "re-run"**, but a new run starts with an empty staging checksums file | transcoder | ✅ FIXED (the message says to move the file and its line before the next run) |
| 629 | **The docs said IPTC is carried into a JXL**: it is not (exiftool cannot write IPTC IIM there), so keywords or captions that exist only in IPTC are not in the master | docs | ✅ FIXED (documented; the lossless JPEG archive keeps everything. Converting IPTC to XMP is a separate change) |

## Round-74 — two runs writing one output, a same-named camera file, a power cut after a delete (2026-11-10)

Found in the 261110 review of the delete and overwrite paths. Regression
tests: `tests/test_review_261110.py` (real codecs, in a folder named with
Japanese, brackets, a space and `%`).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 615 | **Two runs at once could write one output file**: an output was judged when the run planned it and replaced later, with no second look. Two runs mapping different sources to one output file: the second run's archive replaced the first's after the first had verified it and deleted its source | transcoder, encoder, recompressor | ✅ FIXED (the final path is compared with what the run planned right before the swap; a file that changed or appeared meanwhile is refused, the source is kept, exit 1. Out of staging, one file's copy time remains between that check and the move, as for #560) |
| 616 | **A lossy JXL decode with `--sync` replaced a same-named JPEG/PNG with no `jxlphoto-src` marker** (the camera's own file beside the master, say) | transcoder | ✅ FIXED (refused under `--sync`, as an original TIFF master is; `--overwrite` still replaces it) |
| 617 | **A power cut right after a delete could leave the output's data unwritten**: nothing flushed the output to disk before its source was deleted | transcoder, encoder, decoder, recompressor | ✅ FIXED (the output is flushed to disk before the delete — `_flush_to_disk`, identical in the four; a flush that fails keeps the source — so does a read-only output, which cannot be flushed) |
| 618 | **The recompressor deleted a source on the strength of another run's file**: its delete gate trusted "promoted by this run" + the integrity check, so an output another run replaced after the promotion (a valid JXL of another photo) certified the delete | recompressor | ✅ FIXED (the output's size and time are recorded right after the promotion; the gate keeps the source when they changed) |
| 619 | **Two messages pointed at the wrong problem**: a JPEG gone before the delete gate (another run deleted it) was reported as "djxl --reconstruct_jpeg does not reproduce this JPEG; run --repair-jbrd", and a damaged (truncated) output was refused as another source's | transcoder | ✅ FIXED ("the source no longer exists" and "the existing output is DAMAGED"; nothing else changes) |

## Round-73 — a TEMP_DIR that does not exist (2026-11-08)

Found when the owner's execution copy moved `TEMP_DIR` to `E:\TEMP` (the
shortcuts create the folder first; a direct run did not). Regression tests:
`tests/test_work_dir_check.py` (real runs in a Japanese/`[ ]`/`%` folder).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 613 | **The JPEG transcoder never checked `TEMP_DIR`**: pointing at a folder that did not exist, every file failed mid-run at its first temp file (`[Errno 2] No such file or directory: '<TEMP_DIR>\tmp…'`); the other three backends create it before the run | transcoder | ✅ FIXED (created up front, like the others; a path that cannot be a folder is a usage error, exit 2; the script-set `TEMP2_DIR` is checked too) |
| 614 | **A dry run with a missing `TEMP_DIR` failed every marker read** — it only checked that an existing `TEMP_DIR` is a folder, but the planning reads write their exiftool argfiles there; fail closed, but the encoder refused a good master as "belongs to a DIFFERENT file" | all four | ✅ FIXED (the dry run stops first and names the cause; it still creates no folder) |

## Round-72 — the wizard's screens read in a real console (2026-11-05)

Found by going through every screen of the wizard by hand, with the owner,
after v2.22.5. Regression tests: `tests/test_review_screen.py`
(`test_the_film_scan_row`) and `tests/test_ui_layer_everywhere.py`.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 608 | **The review never said where "Existing outputs" came from** — its row is `existing` but the choice was recorded as `overwrite_mode`, so the From column stayed empty (since v2.22.0) | jxl_photo | ✅ FIXED (both keys recorded; an unset origin reads "default") |
| 612 | **A deleting JPEG → JXL run could keep JPEGs whose JXL was fine when the checksum lock was not removed** — Windows refused the lock file's delete while an antivirus held it, the error was ignored, the lock outlived its writer and every other worker of the folder waited 10 s and dropped its provenance line (fail closed: 12 JPEGs kept in the real-photo battery of 2026-11-05, under load) | transcoder | ✅ FIXED (the delete is retried for 5 s; the wait for a held lock is 30 s) |
| 610 | **The detailed view's mode 4 example renamed a folder to itself** — "F:/Photos/JXL_raw/ -> F:/Photos/JXL_raw/" on a TIFF -> JXL run: the source name was a literal JXL | jxl_photo | ✅ FIXED (the source's own format: TIFF_raw -> JXL_raw) |
| 611 | **Auto Mode's folder preview existed only in Rich** — the plain-text screen said nothing about which folders the recommended mode would write | jxl_photo | ✅ FIXED (one table for both) |
| 609 | **Menus 5, 6 and 7 offered the whole user profile as their folder** when no job had run yet: Enter audited (menu 7) or edited (menus 5/6) every JXL under it; an empty answer was read as the current folder | jxl_photo | ✅ FIXED (the last folder used, else no default; an empty answer does nothing) |

## Round-71 — delivery B of the wrapper redesign (2026-11-04)

The 261103 audit's E-H, T-B (the owner's decision: option 1) and W-B, S1/S2
of the 261103 review of delivery A, and the expert-flag check that came with
`build_parser()`. Delivery B also brings the wrapper's "all options" screen,
menus R/C/S and the script settings overlay (not bugs: see the READMEs).
Regression tests: `tests/test_lossy_decode_delete.py`,
`tests/test_marker_anchor.py`, `tests/test_derivative_inputs.py`,
`tests/test_build_parser_and_expert_flags.py` (each fails on the commit
before its fix).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 600 | **A JXL decoded to a JPEG or an 8-bit PNG deleted the JXL.** With `--delete-source`, the transcoder unlinked a 16-bit lossless master after writing a q90 8-bit JPEG of it, behind the HHMM token only — while the decoder's `--depth 8` and the recompressor's derivatives never delete. Now such an output never deletes its source: `--force-convert --decode` to JPEG/8-bit PNG with `--delete-source` exits 2, auto mode and the PNG path keep the JXL per file (`_lossy_decode_keep_reason`), and the wrapper refuses the direct run before the token and drops the delete from a manifest row. The bit-exact JPEG recovery and a 16-bit PNG still delete. | jxl_jpeg_transcoder.py, jxl_photo.py | Changed (owner's decision) |
| 601 | **Modes 6/7 anchored on a folder above the input.** The anchor was the first folder of the ABSOLUTE path matching the marker, so a library under `Lightroom_Export` or `C1_Export` (both match `_EXPORT` by the documented rules) anchored there, not on the real `_EXPORT` below: wrong output folders, mode 7's subfolder never matched. `_marker_anchor_index` (parity-pinned in the four backends) takes the first match at or below the input root, else the closest one above; the wrapper's collision walk follows. | all four backends, jxl_photo.py | Fixed |
| 602 | **A derivative next to its master stopped modes 6/7 on a duplicate output.** The decoder, the recompressor and the transcoder's JPEG/PNG conversion skip the other tools' folders by the names in their settings (#565), so a derivative folder named only on a command line (`--export-jxl-folder 16B_JXL_sRGB`) was still taken: same file names as the masters, same output, the run aborted. They now leave out every file carrying `jxlphoto-derived` in mode 6 and in mode 7 without an explicit subfolder (`_drop_derivative_inputs`, `_drop_derivative_pairs`, the decoder's marker read); a marker that cannot be read keeps the file. The wrapper's manifest collision walk re-checks the files that collide. | jxl_tiff_decoder.py, jxl_recompressor.py, jxl_jpeg_transcoder.py, jxl_photo.py | Fixed |
| 603 | **A `--mode` in the expert flags ran behind checks made for another mode.** The flags are appended last and win in the child's argparse, while the wrapper's in-place and delete confirmations, collision checks and counts had judged the wizard's mode. The wrapper now refuses the run (`_flags_set_mode`). | jxl_photo.py | Fixed |
| 604 | **A typo in the expert flags stopped the run after the HHMM confirmation.** The child's argparse exited 2 only once it started. The wrapper now parses the flags with the child's own parser (`build_parser()`, moved out of `main()` in the encoder, decoder and recompressor; `--help` unchanged) before the run and names the problem (`_expert_flags_problem`); a child that cannot be imported leaves the check to the child, as before. | jxl_photo.py, jxl_tiff_encoder.py, jxl_tiff_decoder.py, jxl_recompressor.py | Fixed |
| 605 | **Menu C ended in a Python traceback for a user name outside the ANSI code page.** The encoder's `--clear-icc-cache` printed the cache folder before `setup_logger` set the console to UTF-8; through a pipe (the wrapper's menu C, a scheduled task) stdout is the ANSI code page, so a folder under a Japanese user name raised `UnicodeEncodeError` — after the cache had been cleared. Found by the delivery B review on Windows (the test was written where stdout is UTF-8). | jxl_tiff_encoder.py | Fixed |
| 606 | **Typing 1 for `--buffering 1` set level 0 (never released).** The Step 7 options screen and menu S listed every choice by position, 0 being the default: `--buffering 1` became 0 — the slowest, most memory-hungry level — and 3 became 2; menu S's `CJXL_BUFFERING` 1 wrote `null`, and `DJXL_OUTPUT_DEPTH` 16 could not be typed. A choice made of numbers is now typed as the number (`none` for None, `-` for the default; `_choice_keys`). | jxl_photo.py | Fixed |
| 607 | **The script settings overlay could turn off the encoder's copy of the original profile (never released).** `EMBED_ICC_IN_JXL` was in the encoder's overlay table: `false` there writes lossy masters without the byte-exact ICC of their TIFF, and a deleting run still deletes the TIFF — a change to what is written and deleted, which the overlay keeps per run. It is a safety setting now (`_OVERLAY_SAFETY_SETTINGS`, the four scripts). | all four backends | Fixed |

## Round-70 — what the 261103 audit left open (2026-11-03)

The rest of the 261103 full-repo audit: eighteen findings, almost all rare
combinations (a cross-volume copy that damages bytes without an error, a
concurrent `--clean-staging`, a split whose folder moved and lost a page), plus
the memory the encoder's Python side held per worker. Regression tests:
`tests/test_audit_a2_transcoder.py`, `tests/test_audit_a2_encoder.py`,
`tests/test_audit_a2_decoder.py`, `tests/test_audit_a2_recompressor.py`,
`tests/test_audit_a2_shared.py` (every behaviour test fails at the base
commit `488e8b6`; the byte-equivalence pins pass on both).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 568 | **A direct JXL → JPEG/PNG of some lossy masters came out with the wrong colour label.** Without `--icc-profile`, djxl writes the output itself. A master whose encode kept the real profile only in XMP (the cautious ICC strategy does this for table-curve and scanner profiles) has its pixels tagged sRGB in the codestream, so the JPEG/PNG was labelled sRGB while holding another space's numbers — and the `jxlphoto-iccprofile` copy was then stripped. Now the direct output gets the master's carried profile, pixels untouched (`_relabel_with_carried_icc`, `_png_replace_icc`, `_jpeg_replace_icc`); a lossy master storing its profile as a whole ICC blob, which djxl does not return in its own space, goes through the ImageMagick float path that `--icc-profile` already used (`_via_magick`). Masters with a native profile keep djxl's JPEG bytes. | jxl_jpeg_transcoder.py | Fixed |
| 569 | **The encoder's worker cap ignored the memory its own process held per worker.** It budgeted cjxl only, while each worker's page array, a uint16 copy of a page that already was uint16, a big-endian copy, the raw PNG buffer and two concatenations added ~1–1.4 GB at 45 MP. `make_png_bytes` now streams the rows through one zlib stream (byte-identical PNG), the page is not copied, and the cap adds `_PYTHON_BYTES_PER_PIXEL` (measured) through a new last parameter of `_memory_capped_workers` (parity-pinned copy in the recompressor). `WORKER_MEMORY_FRACTION` is unchanged. | jxl_tiff_encoder.py, jxl_recompressor.py | Fixed |
| 570 | **The decoder's 256 px preview cost two float64 copies of the whole image** (~2.2 GB per worker at 45 MP, 4 GB at 84 MP). `add_jpeg_preview` converts to 8 bits in blocks of rows with the same formula; the preview is byte-identical. | jxl_tiff_decoder.py | Fixed |
| 571 | **A lossy conversion that lost its metadata still counted as done.** In the transcoder's JPEG/PNG → JXL and JXL → JPEG/PNG conversions, a failed `-tagsfromfile` copy or marker/History write was logged at DEBUG, the file reported OK and `--delete-source` deleted the source behind an output without its IPTC or its provenance markers. `_copy_metadata` now raises on an exiftool failure (exit 0 with "No writable tags" stays a success) and the marker write checks its exit code: the file is an ERROR, its partial output removed, the source kept — the encoder's and the decoder's verdict. | jxl_jpeg_transcoder.py | Fixed |
| 572 | **In place with staging, the copy out of staging replaced the only copy before it was checked.** `_replace_in_place` moved the staged re-encode beside the source and swapped it in, then verified it. A cross-volume move that damages bytes without an error replaced the master. The copy's size, MD5 and integrity are now checked against the staged file before the swap; a mismatch keeps the original. | jxl_recompressor.py | Fixed |
| 573 | **The cautious ICC probe ran at the run's distance, not the file's.** With `--distance 0 --scan-distance 1` a film scan was probed lossless, the lossy-blob refusal never fired, the "embed" verdict was cached under d=0 and the lossy scan stored its scanner profile as a blob. `should_embed_icc_in_png`, `_cautious_should_embed_icc` and `_cautious_test_icc_depth` take the file's distance (new last parameter, default = `CJXL_DISTANCE`), also in the cache key. | jxl_tiff_encoder.py | Fixed |
| 574 | **A lone page of a split was deleted while its siblings stayed.** The recompressor's group veto only saw the pages in the run, so a single-file input (or a sibling filtered out) made one page look like a whole group. The gate now reads each page's `jxlphoto-pages:<N>` (`_read_mpg_pages_batch`) and keeps a group whose pages are not all in the run, or whose count cannot be read. | jxl_recompressor.py | Fixed |
| 575 | **A relative input in a deep working folder reached cjxl/djxl past 260 characters.** `_long_codec_paths` (four copies) only prefixed absolute paths; a relative one is now judged by its absolute form. Only a token that looks like a path counts (a separator or an extension, no `=`, not a number): the first version also turned the recompressor's `-x strip=xmp` into a path from a deep working folder, and cjxl then silently kept the XMP (caught by the 261104 review). | all four backends | Fixed |
| 576 | **A moved split that lost one page split into two groups.** The group id hashes the TIFF's absolute path, so after a drive-letter change or a renamed folder the re-encoded page got a new id while its siblings kept the old one, and the decoder refused both halves. `_adopt_legacy_group_ids` now also adopts the siblings' id when they carry it unanimously and their `jxlphoto-srcsum` proves they come from this TIFF's current bytes, and none declares another page count than this run plans (a changed page set keeps its own id; `_split_group_id` holds the formula). | jxl_tiff_encoder.py | Fixed |
| 577 | **An output folder that is the input under another name was not seen as in place.** `_same_dir` compared strings, so a junction, a subst drive, a UNC share or an 8.3 name of the input skipped the in-place path (group hold, source-changed check) and mode 2's refusal. It now also asks `os.path.samefile`. | jxl_recompressor.py | Fixed |
| 578 | **`--clean-staging` could sweep another run's outputs.** Finished outputs wait in staging until their destination folder is complete — for hours in a large flat run — and only the one-hour age rule protected them from a concurrent sweep. A run writing into staging now holds a locked `.jxlphoto-live-<id>` file there (`_staging_hold` / `_holds_staging` on the processing functions); `_clean_staging` sweeps nothing while another live process holds one, and removes the lock files of runs that died. A lock file younger than a minute counts as held even before it is locked (a run between creating and locking it). Parity-pinned in the four backends. | all four backends | Fixed |
| 579 | **A checksum line that timed out on its lock counted as filed.** `_append_checksum_line` returned nothing either way, so `_file_checksum_lines` reported success and the retry at the end of a staging run was skipped (fail closed: the next deleting run adopted the archive by reconstruction). It now returns False, and the retry runs. | jxl_jpeg_transcoder.py | Fixed |
| 580 | **`--repair-jbrd` gave the repaired archive a new date.** The swap kept exiftool's "now"; the relayout already restored the original mtime, and the repair now does too, so a sync run's decision does not flip. | jxl_jpeg_transcoder.py | Fixed |
| 581 | **With `DELETE_SOURCE_REQUIRE_MD5 = False`, a JXL next to any same-named JPEG could be deleted.** A skipped JXL → JPEG recovery without a checksum line took the structural check of the JPEG on disk as proof. It now needs `djxl --reconstruct_jpeg` to reproduce that JPEG. (Off by default; the overwrite guard already refused the collapsing modes.) | jxl_jpeg_transcoder.py | Fixed |
| 582 | **A failed read or clear of `dc:Relation` left the JXL's internal tokens in the TIFF.** `copy_metadata` ignored both exit codes; the file now fails like any other metadata step (the JXL is kept). | jxl_tiff_decoder.py | Fixed |
| 583 | **The box reorder held the file twice in memory and built it quadratically.** `reorder_jxl_boxes` (three copies) now slices payloads as views and writes box by box; the output bytes are unchanged. | jxl_tiff_encoder.py, jxl_recompressor.py, jxl_jpeg_transcoder.py | Fixed |
| 584 | **The pixel check of a lossy ICC-blob master failed for a misleading reason.** With the `always`/`heuristic` strategies, djxl returns such a master in linear sRGB, so the comparison with the TIFF always failed as "brightness is not the source's" (the TIFF was kept — fail closed). `_decode_jxl_for_verify` (parity-pinned, new last parameter) now names the real cause. | jxl_tiff_encoder.py, jxl_recompressor.py | Fixed |
| 585 | **The TIFF integrity check refused BigTIFF** and accepted a signature whose byte order contradicts its `II`/`MM`. Both checks now accept 42 and 43 in the right byte order only. | jxl_tiff_decoder.py, jxl_jpeg_transcoder.py | Fixed |

## Round-69 — the 261103 full-repo audit (2026-11-03)

A full read of the five scripts and how they meet, with probes for each
finding. Most of what it flagged were rare combinations; these were
confirmed and fixed, then checked by the owner's local review with real
photos (#567 came from that review).
Regression tests: `tests/test_unread_markers.py` (27 fail at the base commit),
`tests/test_thumbnail_box_order.py` (8), `tests/test_other_tool_folders.py`
(9, plus 4 for the `converted_jxl` masters that fail on the first version of
#565), `tests/test_batch_read_progress.py` (19),
`tests/test_wrapper_option_registry.py::test_direct_lossy_decode_says_it_drops_a_rename`
(#567).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 563 | **An unreadable provenance record counted as "no record".** When the planning-time exiftool batch failed or stalled (or returned no entry for a file), `_read_source_markers_batch` left that file as `{src: None, srcsum: None}` — the answer of an old archive without a record — and every overwrite guard let the overwrite through, onto what may be the only copy of another photo (an earlier run deleted its source). The reader now adds `unread`; the guards refuse such an output while `OVERWRITE_GUARD` is on (a warning with it off): encoder `_foreign_overwrite_reason` and its strict guard (never adopted), decoder `main()`, transcoder `_foreign_overwrite_filter` (lossy outputs; jbrd and checksum paths unchanged), recompressor `_foreign_overwrite_refusals` (output or source unread). Strict refusals name the cause; `--restamp-moved` counts unreadable records apart. | all four backends | Fixed |
| 564 | **A restamp moved the Explorer thumbnail behind the image data.** `reorder_jxl_boxes` (three copies) sent every box it did not know to the end of the file. `_rewrite_master_relation` runs it on masters that already carry a thumbnail (`--restamp-moved`, `--restamp-then-sync`, the adopt stamp), so the `uuid` box landed after the codestream, away from its documented place (jxl-thumb reads every box, so Explorer kept showing it — checked in the 261103 review; a reader that stops at the codestream would not). The three copies are now identical and parity-pinned. An unknown box that sat before the codestream now stays there; `--refresh-explorer-thumbnails`, which called such a file current, moves the box back, bytes unchanged (`_thumbnail_box_misplaced`, `_move_thumbnail_before_codestream`; status `REORDERED`). | jxl_tiff_encoder.py, jxl_recompressor.py, jxl_jpeg_transcoder.py | Fixed |
| 565 | **Modes 6/7 took the other scripts' outputs for masters.** Below the export marker the decoder and the recompressor took every JXL, so a master and its derivative (`16B_JXL_small`) or JPEG archive (`JXL_jpeg`) resolved to the same output and the run stopped on the duplicate (exit 2), every time. Both now skip those folders below the marker — each tool's configured value and shipped default, read from the sibling scripts with `ast` (`_sibling_str_settings`, `_other_tool_output_folders`, `_skip_other_tool_output`, parity-pinned); never a folder the encoder writes masters into (`_MASTER_FOLDER_SOURCES`; the first version skipped the transcoder's `converted_jxl`, which is also the encoder's mode 1 folder — caught by the 261103 review before any release), never mode 7's requested subfolder. The wrapper's manifest collision walk mirrors it. | jxl_tiff_decoder.py, jxl_recompressor.py, jxl_photo.py | Fixed |
| 567 | **A direct JXL → JPEG/PNG run dropped a rename in silence.** Only a manifest row passes `--rename-from` on the transcoder's lossy decode; a value left in a direct run's options (a hand-edited preset, or one carried over from a JXL → JXL setting — the wizard never asks for it there) was ignored without a word. It is still not passed (renaming the outputs unasked would be worse), but the run now says so; the lossless recovery's refusal no longer suggests the direct lossy conversion would rename. | jxl_photo.py | Fixed |
| 566 | **A long planning phase looked like a hung child.** The planning-time exiftool batch reads printed nothing until they finished; on a busy disk (#537) a large library could spend an hour silent and the wrapper stopped the child ("No output for 60 min"). Every batch reader now reports between batches once slow (`_batch_read_state`/`_batch_read_tick`, parity-pinned), and the wrapper's limit is the config field `child_idle_timeout_minutes`. | all five scripts | Fixed |

## Round-68 — the EXIF of JPEG → JXL files in IrfanView (2026-11-03)

A limitation documented since v1.7 ("IrfanView hides EXIF of JPEG → JXL
files: Brotli `brob` box"), looked at again after #561. Three copies of one
transcoded JPEG, checked by the owner in IrfanView: the transcoder's output
(`brob` Exif/XMP) showed only the file name; cjxl's own with
`--compress_boxes=0` (plain boxes, but the Exif after the first `jxlp`
box) showed nothing; the transcoder's output with its boxes decompressed in
place showed everything. Regression tests:
`tests/test_jpeg_exif_plain_boxes.py` (all 11 that exist at v2.19.1 fail
there; a 12th covers the new `--compress-metadata`).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 562 | **IrfanView showed no EXIF in JPEG → JXL files.** cjxl Brotli-compresses the Exif/XMP boxes it copies from a JPEG unless given `--compress_boxes=0`, and IrfanView reads the EXIF only from a plain Exif box placed before the XMP and the image data. The transcoder now passes `--compress_boxes=0` on both its encode paths (`_metadata_boxes_flag`; `COMPRESS_METADATA_BOXES = True` / `--compress-metadata` keeps cjxl's compression for the smallest file — a median 2.3 KB per photo, 0.19 % over 23 varied JPEGs). `--repair-jbrd` (menu option 8) also rewrites existing `jbrd` archives whose layout IrfanView cannot read (`_irfanview_layout_problem`: compressed EXIF/XMP, Exif after the XMP or the image data): the JPEG is rebuilt, cjxl gives plain boxes for it, they replace the `brob` ones one for one (`_plain_metadata_copy`), the codestream and the `jbrd` box must come out byte-identical and the copy must rebuild the same JPEG (MD5) before the swap (`_relayout_one_jbrd`: kept modified date, `_changed_since`, new self-hash line in `checksums.md5`); otherwise the file is left as it was. The audit now runs in parallel with N/total progress. | jxl_jpeg_transcoder.py, jxl_photo.py | Fixed |

## Round-67 — EXIF hidden from IrfanView (2026-11-02)

Found by the owner while re-encoding the library with v2.19.0: IrfanView
showed no EXIF in the new masters. Three copies of one master settled it —
a v2.18.0 master (XMP box first) and the v2.19.0 one showed none, the same
v2.19.0 file with only its Exif box moved first showed it; v2.14.0 masters
(Exif first) always did. The encoders of v2.14.0, v2.16.0 and v2.16.2 write
Exif → XMP, v2.17.0_beta1 to v2.19.0 write XMP → Exif. Regression tests:
`tests/test_exif_box_order.py` (8 of the 10 fail against v2.19.0; the plain
recompression and the transcoder were right already and stay as guards).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 561 | **IrfanView showed no EXIF in JXLs written since v2.17.0.** IrfanView reads the EXIF only when the Exif box comes before the XMP box. `reorder_jxl_boxes` moves the metadata boxes ahead of the codestream (IrfanView stops there) but kept their relative order, and since v2.17.0_beta1 the encoder writes the source's XMP as one block in its own exiftool call BEFORE the EXIF (`_preload_xmp_block`, which keeps a scanner's XMP whole) — so every master came out XMP → Exif, and so did the recompressor's derivatives made from them. The reorder now sorts the Exif box (or a `brob` holding one) first in all three backends (`_exif_box_rank`, parity-pinned; stable, so every other box keeps its order). `--refresh-explorer-thumbnails` (menu option 9) also repairs files already written: it moves the Exif box before the XMP box in place (`_exif_after_xml`, `_move_exif_first`; status `REORDERED`), through the same temp copy, whole-codestream SHA-256 comparison, integrity check, kept modified date and atomic swap as the thumbnail rewrite — even where it writes no thumbnail. | jxl_tiff_encoder.py, jxl_recompressor.py, jxl_jpeg_transcoder.py | Fixed |

## Round-66 — leftover split pages, a temp folder exiftool cannot name, lossless JPEG archives without their checksum line, in-place edits racing another run (2026-10-29)

An audit of what changed since v2.15.2, with every finding proved on
synthetic files in hostile folders. None of #551–#556 had a case on the
owner's archive (0 `*_thumbnail*` files under 2024–2026; the outtakes of
#556 were never converted); #557–#560 were not looked for there.
#556 came from killing the OUTTAKES JPEG + APAGAR preset midway on copies of
234 real outtakes; #557 and #558 from asking what else a missing line, or a
jbrd file's missing marker, lets through; #559 and #560 from comparing every
in-place edit and every overwrite with the in-place recompression, which
already checked. Regression tests: `tests/test_audit_261029.py` (the 15 of
#551–#555 all fail against `989b670`; against `025b1dc`, 6 of the 7 of
#556, 3 of the 4 of #557, 3 of the 4 of #558, the 4 of #559 and the 2 of
#560 fail — the others guard the legitimate case: another photo is never
adopted, the same JPEG still syncs) and one in
`tests/test_delete_skipped_children.py` (fails against `025b1dc`).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 551 | **A TIFF re-encoded with fewer pages left its old pages beside the new archive.** The group id hashes the page set (#303), and nothing removed the pages of the previous layout: `--thumbnail-mode exclude` with `--overwrite` after an `auto` archive, a re-export from Capture One (whose thumbnail `auto` drops) of a photo first exported elsewhere, or a scan saved again without its IR page left `photo_page1_thumbnail.jxl` (or `photo_page1.jxl`) under the old id. The decoder then warned "Multi-page group is INCOMPLETE" and wrote an extra TIFF from it, and derivative runs copied it. The `_thumbnail_sync_guard` only covered the other direction (a thumbnail added). Now, for every TIFF the run rewrote completely and that still exists, a leftover THUMBNAIL page (its own name pattern, this TIFF's `jxlphoto-src`, a group id the new pages do not carry) is removed — a reduced-resolution copy of a TIFF that is still there, its new archive verified; a leftover REAL page is never deleted, only reported (KEPT). `_clean_stale_split_pages`. | jxl_tiff_encoder.py | Fixed |
| 552 | **A derivative run made a derivative of every thumbnail page.** The recompressor did not read `jxlphoto-thumb`, so `--output-icc` / `--resize-*` / `--sharpen` (the SRGB and MOBILE presets) wrote a 160×120 copy of the preview a TIFF carried beside the photo's derivative — for every TIFF whose thumbnail page `auto` keeps since v2.17.0. A derivative run now skips those pages (logged once, apart from the #543 policy-skip warning). A plain recompression keeps them: the split stays complete. | jxl_recompressor.py | Fixed |
| 553 | **With `%TEMP%` outside the ANSI code page every exiftool call failed.** The backends pass exiftool an argfile, and its PATH goes on exiftool's command line, which exiftool reads in the ANSI code page: a temp folder with characters that code page does not hold (a Windows user name in another script) gave "Error opening arg file" on every file — loud, nothing written wrong, and reported as "a '%' in its path" when the photo's name had one. Such an argfile now goes to exiftool on stdin (`-@ -`), in the planning-time batch reads too; every other call is unchanged. `_ansi_encodable`, `_argfile_via_stdin` in `_run_captured`, parity-pinned. | jxl_tiff_encoder.py, jxl_tiff_decoder.py, jxl_recompressor.py, jxl_jpeg_transcoder.py | Fixed |
| 554 | **A film scan's delete-skipped or adopt-scan refusal named the wrong flag.** Since v2.17.0 a scan is verified at SCAN_DISTANCE (lossless by default), so a scan archived at the run's distance before v2.17.0 is refused (fail-closed) — and the message said "re-run with the archive's --distance", which changes nothing for a scan. It now adds that the scan is judged at SCAN_DISTANCE and names `--scan-distance same`. `_scan_distance_hint`. | jxl_tiff_encoder.py | Fixed |
| 555 | **The transcoder's resized, sharpened or colour-converted JXL → JPEG/PNG made a copy of every thumbnail page too** — the transcoder's side of #552, found while fixing it: a JPEG export with `--resize-*`/`--sharpen`/`--icc-profile` from a folder of masters wrote a 160×120 `…_page1_thumbnail.jpg` beside each photo. Those sources (marked `jxlphoto-thumb`) are now skipped, in `--force-convert` and in auto mode alike, logged once; a plain decode still converts them. A dry run reads no marker (it runs no subprocess), so its preview still lists them. `_read_thumb_markers_batch`, `_skip_thumbnail_pages`. | jxl_jpeg_transcoder.py | Fixed |
| 556 | **A JPEG → JXL run stopped midway left its archives without their checksum lines, and later deleting runs kept those JPEGs for good.** With staging, the destination `checksums.md5` lines were written only once the WHOLE run was over, while each folder left staging as soon as its last file was done: a run stopped in between (killed, Ctrl+C, a power cut) left every JXL already moved without its line. Nothing was lost — no JPEG was deleted — but every later `--delete-source --delete-skipped` run refused those JXLs ("no checksum to prove it (was it written with --no-md5?)"), so their JPEGs were kept forever, with advice that did not apply. The lines are now filed the moment each JXL lands in its folder; without staging, only after the atomic swap (filed before it, a run stopped in between left the OLD archive under the NEW source's checksum). A jbrd JXL found without a line is adopted when `djxl --reconstruct_jpeg` gives the JPEG back byte for byte — both files hashed before and after that check — and the line is written then; the usual delete gates still run after it. Anything else is refused as before; a dry run does not reconstruct (it runs no subprocess) and says so. A checksum line that cannot be written no longer stops a staging run: it is a warning, and that JPEG is kept. `_adopt_reconstructed_archive`, `_file_checksum_lines`. | jxl_jpeg_transcoder.py | Fixed |
| 557 | **A lossless JPEG archive without its checksum line could be overwritten by another JPEG of the same name.** The overwrite guard (T3 of the 2026-10-08 audit) refuses only on positive evidence, and for a jbrd JXL that evidence was its `checksums.md5` line: an archive whose db had been deleted (as clutter), left behind when only the `.jxl` files were copied, or written with `--no-md5` was overwritten by any same-named JPEG a later `--sync` or `--overwrite` met — the only copy of that photo once its JPEG was gone. The lossless JXL → JPEG recovery had the same gap the other way round: it overwrote an existing JPEG its JXL does not hold. The archive is now its own evidence: `djxl --reconstruct_jpeg` must give that JPEG back, or the overwrite is refused — with `--no-overwrite-guard` too, like every jbrd refusal. A reconstruction that cannot run (djxl < 0.12, a damaged archive) proves nothing, and the old behaviour stands; a dry run does not reconstruct and says how many archives a real run will check. `_lineless_archive_refusal`. | jxl_jpeg_transcoder.py | Fixed |
| 558 | **The recompressor's verbatim copy of a lossless JPEG archive could be overwritten by another file of the same name.** It copies jbrd JXLs verbatim (`--jbrd-policy copy`, the default) and `--delete-source` then deletes their source after an MD5 check, so the copy can be the only one left; but a jbrd file never carries provenance markers, and the overwrite guard let any markerless output be overwritten: a later plain `--sync` in a flat mode (mode 2) with another `foto.jxl` — another archive, or a lossy master through the keep-smaller copy — replaced it, exit 0, no warning. An existing jbrd output is now overwritten only by its own bytes or by an archive of the same JPEG (`djxl --reconstruct_jpeg` on both: archived again at another effort); anything else is refused, `--no-overwrite-guard` or not. A reconstruction that cannot run proves nothing. `_jbrd_overwrite_refusal`, `_reconstructed_jpeg_md5`. | jxl_recompressor.py | Fixed |
| 559 | **Three in-place edits could put back the old version of a file another run rewrote meanwhile.** The encoder's restamp and adopt stamp (`_rewrite_master_relation` — the SYNC preset's `--restamp-then-sync`), the recompressor's `--refresh-explorer-thumbnails` and the transcoder's `--repair-jbrd` copy the file, work on the copy for a second or two (exiftool, a decode for the thumbnail, a reconstruction) and swap it in — without checking that the original was still the file copied. A master re-encoded by another run in that window (a scheduled sync beside a manual run) went back to its old version under its old date; had that run deleted the re-exported TIFF, the new export was gone. The swap now happens only while the file keeps the size and date it had when copied; otherwise it is left untouched and reported as an error (the in-place recompression already checked this). #551's removal of a leftover thumbnail page checks the same between reading its marker and removing it. `_changed_since`, parity-pinned. | jxl_tiff_encoder.py, jxl_recompressor.py, jxl_jpeg_transcoder.py | Fixed |
| 560 | **The decoder could write over a decoded TIFF edited while it decoded.** It judges an existing TIFF (its own decode, not edited since — D5 of the 2026-10-08 audit) when a group's decode starts, and swaps the fresh decode in when it ends — with staging, only once the whole folder is done. An edit saved in between (the decoded TIFF open in Photoshop while a sync runs) was replaced by the fresh decode. The swap now happens only while the TIFF keeps the size and date it had when judged (one that appeared after an "absent" verdict counts as changed); otherwise the fresh decode is discarded, the TIFF left as it is, and the group reported as refused — its JXL is not deleted. `_judged_outputs`, `_output_changed_since_judged`. | jxl_tiff_decoder.py | Fixed |

## Round-65 — a '%' in a file name (2026-10-24)

Found while checking the v2.17.0 film-scan rule against the real-photo
battery: the JXL of its hostile file name (`DSC_0001 (2) 菜の花 [v2] 5%`)
carried no EXIF, so it read as a scan. Present since at least v2.16.2.
Regression tests: `tests/test_percent_in_names.py` (two of its three tests
fail against v2.17.0_beta1; the third guards a path that never broke).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 550 | **A '%' in a file name could lose all of its metadata.** exiftool format-expands the file name given to `-tagsFromFile` and to `<=` (`%d`, `%f`, `%e`, `%o`, with modifiers such as `%.t`), so `photo 5%.tif` or `trip 50%off.jxl` opened a different, missing file: a warning, exit 0, and the output carried none of the source's EXIF — the encoder's JXL, and the TIFF the decoder wrote from such a JXL (no metadata at all). Doubling the `%` does not escape it. The encoder's temp files no longer carry the source's name, and every script copies a source whose path has a `%` through a MIE container (EXIF/IPTC) or the raw XMP packet (the XMP block), whose names are plain: `_exiftool_source`, `_xmp_block_args`, parity-pinned. Names like `100% done` or `5%.jxl` were never affected. | jxl_tiff_encoder.py, jxl_tiff_decoder.py, jxl_recompressor.py, jxl_jpeg_transcoder.py | Fixed |

## Round-64 — film scans and their scanner software (2026-10-23)

The owner opened decoded SilverFast scans (a Provia slide and a Fuji Pro 160
negative, RGB + thumbnail + IR) in SilverFast: no IR channel, no dust
removal, and "Loading..." instead of the browser icon. Variants built by hand
narrowed it down: SilverFast needs its own XMP and the thumbnail page;
compression and its two private tags do not matter (they are kept anyway).
The thumbnail page was dropped by the old `--thumbnail-mode exclude` default
— a behaviour change in v2.17.0, see the version history. Regression tests:
`tests/test_scan_preservation.py` (all 17 fail against `dae22b9`).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 548 | **A scanner's own XMP settings were lost on the way to the JXL and back.** The metadata copy was field by field (`-tagsfromfile -xmp:all`), which carries only what exiftool can WRITE; SilverFast keeps its IR/iSRD settings in a namespace exiftool reads but cannot write, so they never reached the JXL, and the decoded scan was not recognised as having an IR channel. The encoder, the decoder and the recompressor now copy the XMP as one block, in a call of its own before the edits (a block in the same call makes exiftool ignore them); the edit call no longer copies `-xmp:all` (#531), and its `dc:Relation` reset is written as all-`=` lines, which replace the preloaded list where `=` + `+=` would only append. The transcoder's JPEG/PNG outputs keep the field copy (a block cannot be split across JPEG segments). | jxl_tiff_encoder.py, jxl_tiff_decoder.py, jxl_recompressor.py | Fixed |
| 549 | **Private TIFF tags exiftool cannot copy were lost.** SilverFast writes two (35243, an id; 35244, the film name). The encoder now records each private tag (code 32768 and up, byte-sized types, up to 4 KB) as `jxlphoto-tifftag:<code>:<type>:<hex>`, and the decoder writes it back on the same page, through the JPEG-preview rewrite too. All or nothing per page: a page with a larger one (Affinity Photo keeps a 230 MB document beside a 110-byte header) keeps none, and the log says so. | jxl_tiff_encoder.py, jxl_tiff_decoder.py | Fixed |

## Round-63 — the checksum lock under contention (2026-10-23)

The next battery run against the Windows program (built by GitHub this
time) failed another check: a deleting transcoder run kept two JPEGs whose
JXLs it had written. Its log said why: the lock on `checksums.md5` was
refused with ACCESS DENIED. A 16-thread stress test reproduced it on the
Python version. Regression test: `tests/test_md5_lock_access_denied.py`
(two of its three tests fail against `6e1ede3`).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 547 | **A deleting JPEG → JXL run could keep a JPEG whose JXL was fine.** The transcoder records each JXL's checksum in `checksums.md5`, the proof its delete gate reads, under a lock file created O_EXCL. On Windows a create on a lock file another writer is still deleting ("delete pending") fails with ACCESS DENIED, not "exists"; that was treated as a hard failure, so the line was dropped (fail closed) and the JPEG kept: `KEEP (MD5 not confirmed)`, 2 of 25 files in one battery run, and 1–5 lines in 960 in a 16-thread stress test. ACCESS DENIED is now waited for like a held lock, within the same 10 s; a lock that never comes still drops the line. Nothing was ever deleted wrongly. | jxl_jpeg_transcoder.py | Fixed |

## Round-62 — a temp left by a killed run (2026-10-23)

The real-photo battery, run against the Windows program (jxl-photo-exe),
failed one check: after the encoder was killed mid-run, the run that
followed archived all six TIFFs but left a 16 MB `<uuid>_p1 (1).jxl.tmp`
beside them. The kill had landed 92 ms after the first master appeared,
while the second one sat finished and verified, waiting for its rename.
Earlier runs of the same check passed because the kill fell elsewhere. The
bug is in the scripts and affects the Python version the same way.
Regression test: `tests/test_orphan_temps.py` (fails against `a20735f`).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 546 | **A run killed at the wrong moment left its temp file beside the output.** Every output is written to a `<uuid>_<name>.tmp` beside it (or rewritten through one, for a metadata or thumbnail change) and renamed into place. A run killed in between (an idle-timeout kill, Ctrl+C, a power cut) left that temp: never adopted as input (its `.tmp` suffix), but never removed either, and it can be a complete master's size. The battery's kill test hit it when the kill landed in the few milliseconds between a finished master and its rename. Each backend now removes, right after planning, the leftover temps of the outputs it is about to write, and logs each one; temps of other outputs, files without the 32-hex-digit prefix and anything in a dry run stay (`_sweep_orphan_temps`, parity-pinned in the four backends; also run by `--refresh-explorer-thumbnails` and `--repair-jbrd`). | all four backends | Fixed |

## Round-61 — the wizard in a real console (2026-10-22)

While testing the Windows program (jxl-photo-exe) the wizard was driven
through a real pseudo-console (ConPTY), key by key, as a person at the
keyboard: the suite scripts it with a mocked `input()` and the battery runs
presets unattended, so neither had seen what the menu actually prints. Both
bugs are in `jxl_photo.py` and affect the Python version the same way.
Regression test: `tests/test_rich_markup_paths.py` (fails against
`7999617`).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 544 | **Bracketed words in a path vanished from the wizard's screens.** rich reads a bracketed word that starts with a lowercase letter as a style tag and drops it, so `E:\吾妻山 wizard [test] 100%\src` was shown as `E:\吾妻山 wizard  100%\src` in the Step 7 summary and in the `Executing:` line (also the Auto Mode preview, manifest tables, preset lists, error messages). Display only: the command line and the run used the right path. `[FINAL]` and `(2)` were never affected. | wrapper | ✅ FIXED (`_rich_safe()` escapes user text — paths, folder and preset names, messages that carry them — wherever it goes into rich markup; `_print_error`/`_print_success` escape their message) |
| 545 | **End of input at a wizard prompt ended in a traceback.** `main()` turned Ctrl+C into "Cancelled", but an `EOFError` from a prompt escaped: Ctrl+Z then Enter, a closed console, or Ctrl+C itself on Windows, where `input()` can return end-of-line before the KeyboardInterrupt arrives. In a window opened by a double-click the traceback closes with it. | wrapper | ✅ FIXED (`EOFError` is handled like Ctrl+C: "Cancelled (end of input)", exit 130) |

## Round-60 — the wrapper's presets end to end, runs killed mid-write (2026-10-22)

The battery gained two sections run inside the hostile folder: copies of the
owner's four presets (SYNC PHOTOS, SRGB, MOBILE, OUTTAKES JPEG) through
`jxl_photo.py --run-preset` over manifests, on a library laid out like theirs,
each run twice, then a re-export and a renamed event folder; and the encoder,
the in-place recompressor and the transcoder killed (whole process tree) in
the middle of a write, then run again. Both held: no truncated file, no source
deleted without a verified output, and the presets do exactly the expected
work. One reporting gap came out. Regression test:
`tests/test_derivative_policy_skip_warning.py` (real codecs; fails against
`2d41f40`).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 543 | **A derivative run reported the files it wrote no derivative for as ordinary skips.** A derivative (`--output-icc`, `--resize`, `--sharpen`) of a master already at the requested distance (or a finer one, or at its regeneration limit, or without an encode record) follows the usual classification, as documented; a policy answer `copy` becomes a skip there, since a verbatim copy is not the derivative. The run then ended with "Done: 0 recompressed \| … \| 2 skipped" and exit 0, the wrapper said "1 ok", and the derivative folder stayed empty — it read like a folder already up to date. Found with the SRGB preset over masters encoded at d=0.5. | recompressor | ✅ FIXED (after the Done line, a derivative run with policy skips warns how many files got NO derivative and which `--on-*` option writes them. The classification itself is unchanged) |

## Round-59 — hostile paths, long paths and the deleting auto mode (2026-10-22)

An audit that ran the real-photo battery inside a hostile folder (Japanese,
`[ ]`, parentheses, a space and `%`, on another drive than `%TEMP%`) and added
new fixtures from the owner's library: 37 exports from 18 cameras, phones and
a film scanner, 23 film scans (8/16-bit gray, no ICC, scanner profiles, RGB+IR
and alpha 4th samples, 84 MP) and 25 JPEG structures (progressive, 4:4:0,
gray, MPF, broken MakerNotes, an empty file). Japanese, brackets and `%`
passed everywhere; two bugs came out. Regression tests:
`tests/test_long_codec_paths.py` and `tests/test_auto_delete_one_direction.py`
(real codecs; both fail against `abe87c0`).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 541 | **A file whose output path reached 260 characters failed to convert.** cjxl and djxl cannot open a path at or past MAX_PATH even with Windows long paths enabled ("Could not write jxl file", "couldn't load"). Every script writes its output first as a uuid temp beside the final name, ~50 characters longer than the source path, so a source of ~210 characters was enough: 1459 files of the owner's library (mostly old JPEG backups) reach the limit that way. The file was reported as an error and its source kept, so nothing was lost. | encoder, decoder, recompressor, transcoder | ✅ FIXED (`_long_codec_paths`, parity-pinned in the four backends and applied inside `_run_captured`: every absolute path argument of cjxl/djxl of 240 characters or more gets the `\\?\` extended-length prefix, which both codecs accept, Japanese included. exiftool handles long paths itself; ImageMagick is left alone, it only sees short temp paths and reads `?` as a wildcard) |
| 542 | **A deleting auto-mode transcoder run decoded a lossy 16-bit master into a JPEG and deleted the master.** Auto mode converts both ways in one folder. With `--delete-source` (and `--delete-confirm-off`, as in a scheduled task), a folder holding camera JPEGs next to TIFF-encoder masters had each master (a JXL without `jbrd`) decoded to an 8-bit JPEG and deleted; the next run of the same command transcoded that JPEG to JXL and deleted it, leaving a JPEG-quality copy where the 16-bit master was. Lossless archives flipped back and forth the same way (bit-exact, but every run rewrote the folder). The wrapper was not affected: its JPEG -> JXL workflow passes `--force-transcode`, its JXL -> JPEG workflow `--from-jxl`. | transcoder | ✅ FIXED (`cmd_auto`: a run with `--delete-source` leaves every JXL untouched unless the decode direction was asked for with `--from-jxl` (`--decode` on a folder is the lossless recovery, which never reached this path), and says how many it left. Three tests that decoded a JXL folder while deleting now pass `--from-jxl`, and the collision-before-confirmation test uses a jpg/png pair) |

## Round-58 — stale archives and in-place races (2026-10-17)

Found by an external review of v2.15.0 (commit `52bdbe1`) and confirmed
against the code. Both need an unusual setup: a source replaced by a
different file that carries an OLDER date than its output (a restored
backup, a copy that kept its timestamps) together with
`--delete-source --delete-skipped`, or another program writing a JXL while
the recompressor re-encodes it in place. Regression tests:
`tests/test_stale_archive_gate.py` (real codecs; all six fail against
`52bdbe1` via `SAG_SCRIPTS`).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 539 | **`--delete-skipped` deleted a source replaced in place since its output was written.** The gate proved a skipped source with `_provenance_ok`, which returns as soon as the recorded PATH matches — the overwrite guard's question — and never compares `jxlphoto-srcsum` then, not even under `--provenance content`. A source swapped for a different file with an older date was skipped by smart sync (or, in the transcoder, simply because the output existed), and the stale output certified its deletion: only the archive of the OLD version was left. The recompressor's `_markers_match` had the same shape (a master rebuilt from a changed TIFF keeps the TIFF's path id). | encoder, decoder, transcoder (lossy gate), recompressor | ✅ FIXED (`_provenance_proves_archive`, parity-pinned in the encoder/decoder/transcoder: the path test AND the recorded srcsum equal to the source's CURRENT bytes; recompressor `_markers_prove_archive`: marker match AND equal srcsum on both sides. Used by every skipped-source delete gate and its dry-run preview; the overwrite guards keep the path test. An output without a srcsum keeps its source) |
| 540 | **The recompressor's in-place replacement could overwrite a newer version.** `_replace_in_place` swapped the verified re-encode over the source with an atomic `os.replace` but never checked that the source was still the file it had read; `_source_changed_since_read` existed and guarded only the delete gate. A version written by another program during the re-encode was replaced by the re-encode of the old one. A multi-page group replaced page by page, so a check per page alone would still split a document. | recompressor | ✅ FIXED (`_replace_in_place` refuses a changed source: the re-encode is discarded, the file is an error with `_CHANGED_IN_PLACE` as its detail, and the next run re-encodes the new version; `_release_group` checks EVERY page before replacing the first and holds the whole group otherwise) |

---

## Round-57 — the wrapper's last literal fallbacks (2026-10-16)

Found by the v2.15.0 wrapper flag survey
(`AI_tools/261016_DeepSeek_report_wrapper-flag-survey.md`). Harmless in
practice: a wizard run and a preset always carry the wrapper's own quality,
effort and distance (menu option 4, unchanged on purpose since #528), so the
fallbacks were almost never reached, and a PNG output ignores `--quality`.
Regression tests: the five v2.15.0 tests at the end of
`tests/test_wrapper_child_defaults.py` (plus the extended literal scan) fail
against the v2.14.0 wrapper via `JXLPHOTO_SCRIPTS_UNDER_TEST`.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 538 | **The command builders still had literal fallbacks, and a numeric setting of 0 read as "unset".** With no value in the run, the wrapper sent `--distance 0.1` / `--effort 7` to the encoder, `--effort 7` to the recompressor, `--quality 95` / `--effort 7` and `--distance 1.0` to the transcoder, and saved 0.1 / 95 into a preset — literal copies of the scripts' settings. `--quality` also went to JXL → PNG runs, where it does nothing. And `_child_default` read a setting through `value if value else fallback`, so `CJXL_DISTANCE = 0` (lossless) in the recompressor showed up in the wizard as 1.0. | wrapper | ✅ FIXED (`_workflow_or_child`: the run's value, else the script's setting through `_CHILD_OPTION_DEFAULTS`, which gains the encoder's distance/effort, the recompressor's effort and the transcoder's quality/effort; numeric settings read through `_child_number_setting`, where 0 is a value; `--quality` only for JPEG; the transcoder's lossy distance is omitted when the run has none, so its own default applies) |

---

## Round-56 — planning-time exiftool batches on a slow disk (2026-10-16)

Found in the log of the 2026-10-13 scheduled SRGB run of the recompressor
(`G:\2025`, 10:44–11:11): all nine planning-time marker batches of 3 454 files
hit the fixed 180 s limit, so those files could not be checked for "another
origin". Harmless that run (an unreadable marker only skips that check), but a
fixed limit per 400 files does not scale. Measured on the same disk the next
day, with nothing else running, a re-run of the same reads finished without a
timeout: the disk had been several times slower, and a fixed limit cannot tell
slow from hung. Regression tests: `tests/test_batch_stall.py` (W1–W5 and W7 fail against
v2.14.0; W8 pins that an error while polling still kills the child).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 537 | **A slow disk made every planning-time marker batch give up.** Each batch of up to 400 paths ran under a fixed wall-clock limit (180 s; 120 s in the decoder's multipage reader); a busy disk pushed batches past it, the reads were reported as failed and the files as "cannot be verified". Nothing was written wrongly, but the checks the batch existed for were skipped. Now a batch is stopped only when exiftool has printed nothing for `EXIFTOOL_BATCH_STALL` seconds (a hang), or after `EXIFTOOL_BATCH_TIMEOUT` seconds in all; a slow disk keeps printing and is left to finish. | all four | ✅ FIXED (`_run_captured(..., stall=)`, the eleven batch sites; settings `EXIFTOOL_BATCH_STALL = 180`, `EXIFTOOL_BATCH_TIMEOUT = 1800`) |

---

## Round-55 — the overwrite guard and `--provenance` (2026-10-13)

Found while planning the switchable overwrite guard of v2.14.0
(`AI_tools/261013_Claude_plan_overwrite-guard.md`) and reviewing it. None of
them could lose a file: #532 and #533 made `--provenance` look inert or kept it
from reaching the child, #534 touched only file dates and box order, #535 only
the worker count. Regression tests: `tests/test_overwrite_guard.py` R7 (#534)
and R8 (#532), U5 (#533), `tests/test_resize_memory_cap.py` (#535) — each fails
against v2.13.0.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 532 | **`--provenance` was reported inert when it was not.** The encoder warned "has no effect without --delete-source" and "has no effect in mode N", the decoder the first of the two. Wrong since v2.8.0 (#496–#499), when every run started checking the provenance of each output it overwrites, in every mode — a user who read the warning dropped the one option that lets a moved folder re-encode. | encoder, decoder | ✅ FIXED (warnings removed; the transcoder's, which is correct, kept) |
| 533 | **The wrapper passed a saved `--provenance` choice only to delete runs.** Every `_append_provenance_flags` call sat inside the `delete_source` branch, so a preset could not pick `content` for the overwrite check of a plain sync. | wrapper | ✅ FIXED (the eight calls moved out of the branch) |
| 534 | **The `--provenance adopt` stamp rewrote the master in place, carelessly.** One exiftool call on the archive itself: the JXL got a new date (every derivative run then re-derived it), exiftool's appended boxes left the EXIF after the codestream (IrfanView stops reading there), and nothing re-checked the file. | encoder | ✅ FIXED (`_rewrite_master_relation`: temp copy, box reorder, integrity check, read-back of the record, original date restored, atomic `os.replace` — shared with `--restamp-moved`) |
| 535 | **The recompressor's memory cap sized a resized derivative's encode by the source.** `_memory_capped_pipeline` received the source's pixel count only, so a 2048 px copy of a 45 MP master at d=1 e=9 was budgeted at ~11 GB per cjxl: 6 workers (3 encoding) on a machine with 42 GB to commit, where the real encode is ~3 MP. | recompressor | ✅ FIXED (`cjxl_pixels`: the largest output `_resize_geometry` gives; the side steps still use the full size; unknown dimensions keep the full estimate — 27 workers on the same machine) |
| 536 | **The D50 patch was documented as a Capture One bug that made cjxl fail.** The illuminant it rewrites comes from Kodak's `ProPhoto.icm` (Z stored as `0xD32B`, 2/65536 off the spec's `0xD32D`), which Capture One embeds unchanged; no cjxl failure was ever traced to it, and the "Capture One writes X = 0.964202, Z = 0.824905" given as the error are the exact spec values. Elle profiles carry the exact bytes, which is why the patch stopped changing anything once exports moved to them. | encoder (docs) | ✅ FIXED (README section, setting comments; the code is unchanged) |

---

## Round-54 — the recompressor doubled the lists it appended to (2026-10-13)

Found while reviewing the `xmpMM:History` entry of v2.13.0
(`AI_tools/261013_Claude_review_xmp-history.md`): the History entry came out
twice, and the same mechanism was already at work on `dc:Relation`. Never on
a master written by the toolkit — a file with `jxlphoto-*` tokens gains no
origin, so nothing is appended to its Relation. Regression test:
`tests/test_xmp_history.py::test_h11_recompressor_never_doubles_a_list_it_appends_to`
(real codecs; fails against v2.12.0 with the value twice).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 531 | **A recompressed third-party JXL came back with its `dc:Relation` values doubled.** cjxl carries the source's XMP into its output, and the restamp then copies the same XMP with `-tagsfromfile -xmp:all`; wherever that call also appends to a list (`+=`), exiftool adds the copied list to the carried one. A JXL from another program with its own `dc:Relation` values got each of them twice next to the new `jxlphoto-origin` (v2.10.0–v2.12.0). | recompressor | ✅ FIXED (cjxl runs with `-x strip=xmp`: the restamp rebuilds the XMP alone, so every list keeps its entries once. Side effect: an XMP field in a namespace exiftool does not know is no longer carried, as in every other script — `docs/metadata_written.md`) |

---

## Round-53 — one provenance pair in the transcoder's outputs (2026-10-11)

Seen while probing the `jxlphoto-origin` marker of v2.10.0
(`AI_tools/261010_Claude_review_origin-marker.md`). Hardening: every reader
keeps the LAST `jxlphoto-src` value, and the transcoder's own pair is always
written last, so no gate ever erred. Regression tests:
`tests/test_regen_origin.py` R4/R4b/R4c (real codecs; fail against v2.10.0
with 2 and 3 pairs) and the battery check "transcoder decode of a master: one
src/srcsum pair, its own".

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 530 | **A transcoder output carried its source's provenance pair next to its own.** `_copy_metadata` copies the whole bag, so a JPEG/PNG decoded from a master kept the master's `jxlphoto-src`/`srcsum` (naming the TIFF) before the transcoder's pair (naming the JXL), and a JXL re-encoded from that JPEG carried three pairs. Correct only because every reader keeps the last value; a reader keeping the first would have let a decode prove the TIFF archived. | transcoder | ✅ FIXED (`_inherited_marker_removal_lines`: the same exiftool call that adds the output's pair removes the copied ones — non-jbrd encode and non-derivative decode) |

---

## Round-52 — the recompressor's `--output-icc` is reset between runs (2026-10-10)

Found while reviewing the cjxl-slots change of v2.9.0
(`AI_tools/261010_Claude_review_cjxl-slots.md`). Only a caller that runs the
recompressor's `main()` twice in one process could meet it — the test suite;
the wrapper runs each script as a subprocess. Regression test:
`tests/test_round52_output_icc_reset.py` (fails against v2.8.2). Nothing a
codec or exiftool writes is involved, so there is no real-codec test.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 529 | **A second in-process run inherited `--output-icc`.** `main()` assigned `OUTPUT_ICC` only when the flag was given, and the setting was missing from `_RUN_DEFAULTS`, so a later `main()` in the same process without the flag kept the first run's target and planned a colour-converted derivative. Same class as the encoder's #431. | recompressor | ✅ FIXED (`OUTPUT_ICC` joins `_RUN_DEFAULTS`: every run starts from the setting at the top of the script) |

---

## Round-51 — the wizard's defaults are the scripts' settings (2026-10-09)

Found while closing round 50 (`AI_tools/261008_Claude_report_audit-leftovers.md`).
Harmless with the shipped settings, which the literals matched. Regression
tests: `tests/test_wrapper_child_defaults.py` (every scenario fails against the
v2.8.1 wrapper via `JXLPHOTO_SCRIPTS_UNDER_TEST`). Nothing a codec or exiftool
writes is involved, so there is no real-codec test.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 528 | **The wizard's defaults were literal copies of the scripts' settings.** For the options it puts on a child's command line — multi-page and thumbnail mode, thumbnail suffix, D50 patch, encode tag, RAM for the PNG intermediate, TIFF compression, bit depth, JPEG preview, depth policy, multi-page reconstruction, provenance check, the recompressor's distance — the wizard fell back to the shipped value (`last_multipage_mode or 'split'`) whenever it had no remembered answer. An edit at the top of a script (`MULTIPAGE_TIFF_MODE = "split_all"`) was overridden by a fresh wizard run, by Step 6A answered "no", and by every preset that stored no answer. Three `"_EXPORT"` literals repeated the wrapper's own marker setting. | wrapper | ✅ FIXED (`_child_default` reads each option's setting from its script through one table, `_CHILD_OPTION_DEFAULTS`, whose fallbacks a test pins to the shipped settings; a remembered `last_*` answer still comes first, and a typo falls back to the setting; the marker literals read `ToolConfig.export_marker`. Unchanged on purpose: the wrapper's own settings (workers, quality, effort, the TIFF → JXL distance, set in menu option 4) and the transcoder's lossy distance, which has no setting at the top of its script) |

---

## Round-50 — what the 261008 audit left open (2026-10-08)

The low-severity findings v2.8.0 left for later (`AI_tools/261008_Claude_report_audit-fixes.md`,
"O que NÃO foi feito"). None of them lost a photo; most are edge cases a
normal library never meets. Regression tests:
`tests/test_audit_261008_leftovers.py` (real cjxl/djxl/exiftool where the
item touches what they write; every scenario test fails against the v2.8.0
scripts via `JXLPHOTO_SCRIPTS_UNDER_TEST`). The real-photo battery gained
two decoder checks (an edited decode on a real 16-bit TIFF).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 521 | **A 4th channel came back as transparency.** JPEG XL stores a TIFF's 2nd/4th channel as alpha and keeps no TIFF role for it, so the decoder wrote every such channel as unassociated alpha (ExtraSamples=2): an RGB+IR scan's IR channel (ExtraSamples=0) or an associated alpha (1) changed role in the round trip. The pixels were intact (#514 keeps them so in lossy encodes). | encoder, decoder | ✅ FIXED (the encoder records the page's ExtraSamples in `jxlphoto-extrasamples:`, and the decoder restores it on the main writer and on the JPEG-preview rewrite; JXLs without the marker keep the old default. The marker never reaches the TIFF, and a re-encode writes it once) |
| 522 | **A decoded TIFF edited afterwards was decoded over.** Photoshop keeps the XMP, so a retouched decode still carried the `jxlphoto-src` marker naming its JXL: once the JXL was newer (recompressed, re-encoded), the smart sync decoded over the edit, and `--delete-skipped` could delete the JXL on the strength of the edited TIFF. | decoder | ✅ FIXED (every decode records its pixels in `jxlphoto-pixsum:<pages>:<md5>`; before overwriting one of its own TIFFs, and before a skipped TIFF certifies a deletion, the decoder compares — an edit is refused (status "refused"; `--overwrite` still replaces it) and keeps the JXL. TIFFs decoded before v2.8.1 carry no record and are handled as before. The dry run previews both) |
| 523 | **A JXL cut exactly at a `jxlp` box boundary passed the integrity check.** A codestream split into `jxlp` boxes is complete only when its last box carries the "last" bit; the box walk checked the chain's shape and length, not that bit, so a file truncated between two `jxlp` boxes passed every delete gate. Never seen in a real run (cjxl and exiftool write `jxlc`); hardening. | encoder, recompressor, transcoder | ✅ FIXED (`_verify_jxl_integrity` (parity-pinned) and the transcoder's `_verify_file_integrity` read each `jxlp` index: they must count up from 0, the last must carry the high bit, and `jxlc` and `jxlp` must not mix) |
| 524 | **The decoder's dry run promised deletions a degraded decode would not make.** v2.8.0 keeps the JXL of a `--depth 8` decode of a deeper master and of a `--basic` decode that drops the profile recorded in XMP (#505), but `--dry-run --delete-source` still counted them as "would be DELETED". | decoder | ✅ FIXED (the depth-8 keeps are counted from the depth marker; the `--basic` ones — decided only after djxl runs — are announced as "may be KEPT" from one batched read of the XMP profile) |
| 525 | **The transcoder converted INTO a scanner profile.** `--icc-profile <file>` accepted a profile with A2B tables and no B2A (an input profile such as SilverFast's `SFprofT`), which cannot be a faithful conversion target (#502: 27 dB on a real scan); only the "keep the source profile" path refused it. | transcoder | ✅ FIXED (refused up front, exit 2, like the recompressor's `--output-icc`) |
| 526 | **Step 6 offered a derivative after `[D]`.** With delete originals already chosen in Step 4, the wizard still asked for a colour conversion, resize or sharpening (JXL → JXL, JXL → JPEG/PNG); the combination was refused only after the Step 7 YES. | wrapper | ✅ FIXED (Step 6 skips those questions with `[D]` on, says why, and drops earlier answers) |
| 527 | **The manifest collision scan modelled only page 0 of a split TIFF.** A split writes `foto_page1.jxl` next to `foto.jxl`; another entry's `foto_page1.tif` writes the same name. The scan compared stems only, so it passed; the child refused the overwrite (#496) and nothing was lost, but the manifest started anyway. | wrapper, encoder | ✅ FIXED (for TIFF → JXL, a page-shaped stem next to its base stem in one output folder is checked against the encoder's own page plan (`_planned_page_names`, pinned to `convert_multipage`), reading only those TIFF headers; the run's multi-page settings are honoured) |

---

## Round-49 — the 261008 audit (2026-10-08)

Found by a read-only audit of the four backends and the wrapper
(`AI_tools/261008_Claude_audit_scripts.md`), every data-loss finding
reproduced with real photos before the fix. Regression tests:
`tests/test_audit_261008_x1.py` (real cjxl/djxl/exiftool, the scripts run as
subprocesses; the scenario tests fail against the pre-fix scripts via
`JXLPHOTO_SCRIPTS_UNDER_TEST`), `tests/test_audit_261008_r1.py` (colour),
`tests/test_audit_261008_x2.py` (source identity) and
`tests/test_audit_261008_gates.py` (delete gates) and
`tests/test_audit_261008_wrapper.py` (wrapper),
`tests/test_audit_261008_item6.py`, `tests/test_staging_promotion.py` and
`tests/test_audit_261008_item7.py`.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 496 | **#268 was only half fixed: a plain sync overwrote the archive of a photo an earlier run had deleted.** The cross-run provenance guard ran only when the CURRENT run had `--delete-source` in a folder-collapsing mode ("without deletion an overwrite is recoverable"). That holds for the new source only: the existing output's own TIFF may have been deleted by an earlier run, and then the overwrite is the loss. Reproduced with real 45 MP TIFFs: mode 2, run 1 archives and deletes `A/foto.tif`, run 2 (no delete flag — every scheduled preset is one) re-encodes `B/foto.tif` over `out/foto.jxl`. And every mode collapses names: in mode 8 `foto.tif` and `foto.tiff` both write `foto.jxl` (lost with `--delete-source` on both runs). A jbrd JXL (the transcoder's lossless JPEG archive) at the output path was overwritten the same way. | encoder | ✅ FIXED (every run now reads, in one batch, the markers of each existing output it is about to OVERWRITE and refuses — exit 1, listed in the failures, previewed by `--dry-run` — when the marker names a different source (`--provenance content` still accepts matching bytes) or the output is a jbrd JPEG archive; a markerless output is overwritten as before. The strict delete-time guard is unchanged) |
| 497 | **The decoder's twin of #496, and the smart sync trusted any marker.** The guard ran only with `--delete-source` in a collapsing mode, and the smart sync treated any TIFF carrying a `jxlphoto-src` marker as "ours" — including the decode of a DIFFERENT same-named JXL. Reproduced: mode 2, run 1 decodes `A/foto.jxl` and deletes it, run 2 (no delete) overwrites `out/foto.tif` — the only copy of photo A — with `B/foto.jxl`'s decode. | decoder | ✅ FIXED (`_decode_output_is_ours(tiff, src_paths)` requires the marker to MATCH these JXLs (`_provenance_ok`) in both smart-sync directions; a TIFF this run would overwrite (`--overwrite`, or the JXL is newer) whose marker names other JXLs is refused at planning time as an error, `--overwrite` included; the up-to-date direction reports it as refused, never as "up to date") |
| 498 | **The recompressor overwrote another photo's archive, warning only in modes 1/3.** No provenance check without `--delete-source`; the warning `_warn_foreign_overwrite` ran only in the folder-preserving modes, so in modes 2/4/5/6/7 — where same-named sources meet — a foreign archive was replaced in silence (reproduced with real JXLs in mode 2). | recompressor | ✅ FIXED (`_foreign_overwrite_refusals` replaces the warning: in every mode, an output about to be overwritten whose markers name a different origin is refused — exit 1, failures, dry-run preview — and a refused page still vetoes its multi-page siblings' deletion. The battery's "foreign output is warned (and proceeds)" check now expects the refusal) |
| 499 | **The transcoder's twin of #496.** `_provenance_filter` returned early without `--delete-source` in a collapsing mode, so `--sync`/`--overwrite` replaced the lossless archive of a JPEG an earlier run had deleted (reproduced with a real JPEG, mode 2: `RECONVERT` over `out/foto.jxl`). | transcoder | ✅ FIXED (`_foreign_overwrite_filter`: every `--sync`/`--overwrite` run refuses to overwrite an output that is provably another source's — a marker naming a different file, a jbrd archive whose recorded `checksums.md5` hash is not this JPEG's, or on the JXL→JPEG recovery an existing JPEG that is not the one the JXL recorded. No record either way keeps the old behaviour; a hash that cannot be computed refuses) |
| 500 | **`--provenance content` in the recompressor was not a superset of `path`.** `_markers_match` compared only the srcsum in content mode, so a master re-exported in place (same path, new bytes) was refused with `content` and accepted with `path` — the opposite of the help ("also accepts") and of `_provenance_ok` in the other three scripts. Fail-closed, but confusing. | recompressor | ✅ FIXED (content accepts a matching path OR a matching srcsum; `tests/test_recompressor.py::TestMarkersMatch` updated) |
| 501 | **Recompressing a scan master changed its colours.** A profile with no native JPEG XL form (table curves, scanner LUTs — the owner's film scans use `SFprofT`, A2B tables and no B2A) was handled as `cjxl src.jxl out.jxl`: a LOSSLESS master re-encoded lossy became a "lossy ICC blob", which the toolkit decodes through linear sRGB and converts back — measured on a real scan at **27 dB** (the A2B-only profile has no faithful way back) — and recompressing that file again had cjxl read it as linear sRGB and write native linear sRGB under the old XMP profile: **18 dB**. The battery ran exactly this chain on the real scan and passed (it checked markers, not colours). | recompressor | ✅ FIXED (`_recompress_encode`: `jxlinfo` triage (header only) sends native-colour files down the old path; for an ICC source a real decode decides — a lossy-blob source is never re-encoded (`COPY (lossy ICC blob)`, in place left as it is), a profile with no native form (probed once per run on a 16x16 image, `_icc_has_native_form`) is encoded tagged sRGB with the profile in XMP CreatorTool, the encoder's "skip". Real scan crop: 27.2 / 18.0 dB → 48.7 / 46.6 dB; camera files byte-identical to before. New battery check: the in-place multi-page scan is decoded and compared with the original scan (≥ 40 dB)) |
| 502 | **Derivatives of such masters had the same problem, and an A2B-only profile was used as a conversion target.** A "keep" derivative (resize/sharpen) of a lossless table-curve master was written as a lossy ICC blob; a "keep" derivative of a lossy blob converted linear sRGB back INTO the master's profile — impossible to do faithfully for a scanner profile without B2A; `--output-icc` accepted such a profile. | recompressor, transcoder | ✅ FIXED (`_derive_pixels` encodes a profile with no native form tagged sRGB with the profile in XMP and returns it as `skip_icc`; a conversion INTO a profile with A2B and no B2A (`_icc_a2b_only`, parity-pinned) is refused — the derivative errors, `--output-icc` exits 2, the transcoder refuses the "keep" conversion of such a blob) |
| 503 | **The decoder deleted the JXL after an approximate decode.** A lossy ICC blob of an A2B-only (scanner) profile can only be converted back approximately (27 dB on a real scan), yet `--delete-source` treated the TIFF as a copy of the master. | decoder | ✅ FIXED (the decode is still written, with a warning; such a JXL is recorded in `_unfaithful_decodes` and the delete gate keeps it: `KEPT ... store(s) a scanner profile (no B2A table) as a lossy ICC blob`) |
| 504 | **A source re-exported during the run was deleted without ever being read.** The delete gate runs only after the whole pool drains — hours on a big batch — and nothing recorded which file the run had read: a TIFF re-exported by the editor in that window (or a JXL replaced by another tool) was unlinked on the strength of the output made from its old version. Reproduced with a real TIFF. The lossless JPEG transcode was safe (it reconstructs and compares with the file on disk at delete time). | encoder, decoder, recompressor, transcoder (lossy) | ✅ FIXED (`_record_source_identity` stores each source's `(st_size, st_mtime_ns)` when the work is handed to the pool; `_source_changed_since_read` re-stats it right before the unlink and keeps the source when it changed or vanished: `KEEP (source changed since this run read it ...)`. Parity-pinned in the four backends; a multi-page group / recompressor group is kept whole) |
| 505 | **The decoder deleted the master after a degraded decode.** Only `--matrix` was blocked; `--depth 8` from a 16-bit master (TIFF uint8), `--none` (no profile, no XMP/IPTC) and `--basic` on a file whose real profile lives in XMP (an encoder "skip" file: the TIFF gets djxl's sRGB tag) all deleted the JXL. Reproduced with real photos for `--depth 8` and `--none`. | decoder | ✅ FIXED (`--none` + `--delete-source` exits 2 before anything runs; a page decoded at 8 bits from a deeper — or unrecorded — source, or by `--basic` with a profile different from the XMP one, is recorded in `_degraded_decodes` and the gate keeps the group: "the TIFF is a degraded copy ..., not the master") |
| 506 | **Lossy `--delete-skipped` deleted the master for ANY same-named JPEG/PNG.** The lossy gate was "structural check only — nothing can prove it", although every lossy output the transcoder writes carries its source's `jxlphoto-src`/`srcsum`. Reproduced: a master JXL (TIFF already deleted) next to an unrelated `foto.jpg` was deleted as "already archived". | transcoder | ✅ FIXED (both lossy gates — `cmd_convert` and auto mode — read the skipped outputs' markers in one batch and require `_provenance_ok`; a jbrd output keeps its reconstruction proof. Setting comment, `--help`, the run's NOTE and the wrapper/READMEs no longer say "nothing can prove it") |
| 507 | **A JPEG cut in half passed the JPEG integrity check.** `_verify_file_integrity` accepted an `FF D9` anywhere in the file — and the EXIF thumbnail inside APP1 is a whole JPEG with its own EOI near the start. A real camera JPEG truncated at 50 % passed (the only structural gate of the lossy deletes, and of a lossless decode without an MD5). | transcoder | ✅ FIXED (`_jpeg_main_eoi` walks the marker chain from the SOI — length-prefixed segments skipped, entropy-coded data scanned for its terminating marker — and passes only on the EOI of the MAIN image; data after it (Motion Photos) is still fine) |
| 508 | **The delete-skipped texts still said "a file with the same name would pass".** The encoder's warning and help, the decoder's warning and the wrapper's `[D]` panel described the gate as structural-only, although the encoder (E-1), the decoder (D-2) and the recompressor (#419) already required the matching provenance marker (and the transcoder's lossy gate does now, #506). The transcoder's and the recompressor's "`--provenance` has no effect without `--delete-source`" became wrong with #496–#499. | encoder, decoder, transcoder, recompressor, wrapper, docs | ✅ FIXED (texts say what backs the delete — the marker names the source FILE, not its pixels; the transcoder warns about `--provenance` only when nothing can overwrite or delete, the recompressor's warning is gone: its smart-sync default overwrites) |
| 509 | **The `[D]` panel counted a different set of files than the run deletes.** "About to delete originals" — the count that makes a wrong folder visible before the HHMM token — is drawn in Step 4, before Step 5 sets the export marker, the mode-7 subfolder and the output folder. Reproduced with real photos: the panel said 3 TIFFs, the mode-7 run with subfolder `TIFF16` converted and deleted 2. | wrapper | ✅ FIXED (Step 7 recounts with the final settings when `--delete-source` is armed — `DELETE SOURCE: ON (!) — N TIFF file(s) in scope` — and says when the `[D]` panel's count differed) |
| 510 | **"Convert to sRGB?" + `[D]` deleted the master after a colour conversion.** The manifest's OutputICC rows never received `--delete-source` (a colour conversion is a derivative), but the direct route sent `--icc-profile sRGB` with it, and the transcoder deleted the 16-bit wide-gamut master after writing an 8-bit sRGB JPEG; the recompressor's `--output-icc` never deletes. | wrapper, transcoder | ✅ FIXED (the transcoder refuses `--icc-profile`/`--to-srgb` with `--delete-source`/`--delete-skipped` outside the lossless transcode route (exit 2); the wrapper refuses the pair before the HHMM token and never emits it from a manifest row) |
| 511 | **A master encoded from a decoded derivative was marked as a derivative.** `jxlphoto-derived:` was not among the encoder's internal dc:Relation prefixes nor the decoder's internal markers: master → sRGB derivative → decoded TIFF → encoded again gave a NEW master carrying `jxlphoto-derived:sRGB/...` AND `jxlphoto-src` — and the derivative guards ("only overwrite our own derivatives") would treat that master as one and overwrite it when the recipe changed. Reproduced with real photos. | encoder, decoder | ✅ FIXED (`DERIVED_XMP_PREFIX` defined in both, matching the recompressor's and transcoder's; the encoder never copies it into a master, the decoder never into a TIFF) |
| 512 | **An image kept in a SubIFD was deleted unarchived.** tifffile's `pages` is the main IFD chain only; a TIFF/EP- or DNG-style file keeps a small preview in IFD0 and the full image in a SubIFD. `--multipage-mode skip/ignore/split_all` archived the preview and `--delete-source` deleted the file. | encoder | ✅ FIXED (`_note_subifd_images`: a source with SubIFDs is recorded as having discarded real pages, so no gate deletes it, and the run warns `SubIFD image(s) NOT encoded`. The SubIFDs are still not encoded) |
| 513 | **Promoting an output out of staging over an existing one was not atomic.** `shutil.move` onto an existing file is copy2 + unlink on Windows — even on one volume — and copy2 truncates the destination first: a kill or power cut mid-copy destroyed the old archive and left a partial file with a fresh mtime that smart sync then treats as up to date. A failed copy over an existing output was even deleted by the cleanup. | encoder, decoder, transcoder, recompressor | ✅ FIXED (`_promote_from_staging`, all four copies: move to `<uuid>_<name>.tmp` in the destination folder, then `os.replace`; on failure a complete temp is put in place, a partial one removed — the final name holds the old file or the complete new one, never a mix) |
| 514 | **Lossy encodes rewrote the colour under a zero 4th channel.** A 2nd/4th channel reaches cjxl as alpha, and lossy cjxl defaults to `--keep_invisible=0`: for an RGB+IR scan stored as 4 channels the image under the dust (IR = 0) came back 80x worse than asked (mean error 1601 vs 19 elsewhere). | encoder, recompressor | ✅ FIXED (`--keep_invisible=1` on lossy pages with 2/4 channels in the encoder, on every lossy encode in the recompressor — a no-op without such a channel; derivative bytes unchanged. The ExtraSamples type (IR vs alpha) was still written back as unassociated alpha — fixed in v2.8.1, #521) |
| 515 | **The encoder skipped the decoder's output folders by a literal copy of their default names.** `_DECODER_OUTPUT_FOLDERS` repeated `16B_TIFF`/`TIFF_16bits`/`converted_tiff`: a user who renamed them in `jxl_tiff_decoder.py` had modes 6/7 pick the decoded TIFFs up again — a duplicate-output abort while the original existed, or a lossy re-encode of a decode once it was gone. | encoder | ✅ FIXED (the names are read from the decoder's settings with `ast` — nothing imported or executed — plus the shipped defaults; the wrapper's mode-6 preview asks the encoder for the same set) |
| 516 | **The wrapper named the children's default output folders, not their settings.** `_dest_folder_names` (the "About to delete originals" panel, the previews, the manifest generator) and the mode-6 preview's skip list were literals: an edited script showed the shipped folder name. | wrapper | ✅ FIXED (`_child_setting` reads CONVERTED_*_FOLDER / *_FOLDER_NAME / RECOVERED_JPEG_FOLDER from the child; the literals are only fallbacks) |
| 517 | **The idle-timeout kill left the child's codecs running.** On Windows `Popen.kill()` terminates the Python child alone: cjxl/djxl/exiftool kept running and left their `<uuid>_name.tmp` files beside the finals, where no sweep looks. | wrapper | ✅ FIXED (`_kill_process_tree`: `taskkill /F /T` on the child's process tree, then `kill()`; used by the idle timeout, Ctrl+C and the final wait) |
| 518 | **JXL → TIFF with decode mode 'none' and `[D]` was not refused up front.** The wizard offered it and the run went as far as the child (which now refuses it, #505); bit depth 8 / 'basic' with `[D]` gave no hint that the JXLs may be kept. | wrapper | ✅ FIXED (`execute_workflow` refuses 'none' + delete before the HHMM token and notes that depth 8 / 'basic' keep the JXLs of a degraded decode) |
| 519 | **The manifest recap undercounted deletions without saying so.** "SOURCES DELETED" adds up the children's `##JXLSUM##` lines; a child killed by the idle timeout, crashed or interrupted emits none, so what its delete gate had already removed was missing from the total. | wrapper | ✅ FIXED (entries that ran with `--delete-source` and ended without a summary are listed: `NOT COUNTED: N entries with --delete-source ended without a summary (killed) ...`) |
| 520 | **Auto Mode recommended mode 7 after looking at three export folders only.** Mode 7 takes ONE subfolder name for the whole run; a 4th export folder keeping its files under another name was then silently left out. | wrapper | ✅ FIXED (every export folder is examined, stopping at the second subfolder name, when the answer is mode 6) |

---

## Round-48 — what `--buffering 1` really costs (2026-10-06)

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 480 | **The `--buffering 1` advice was wrong at effort 8–9.** Since v2.6.0 the memory-cap warning, the docs and the wrapper README recommended `--buffering 1` for any whole-image setting, "files ~2 % larger" — a size measured at effort 7 only; quality was never measured. Measured now with cjxl 0.12.0 on four real photos (SSIMULACRA2 + Butteraugli): at effort 7 / d=3, streaming is the same image ~1.5 % larger (the advice holds); at effort 9 / d=3, a streamed encode is **effort 7's file** (identical metrics, sizes within 0.3 %) — the extra effort is not used — while the default whole-image effort-9 encode is 7–10 % smaller. The scheduled MOBILE preset (d=3, e=9, `--buffering 1`) was paying for effort 9 and getting effort 7. | encoder, recompressor, docs | ✅ FIXED (the memory-cap warning is effort-aware: at effort 8+ it says a streamed encode is effort 7's file and suggests effort 7; at effort 7 it keeps the `--buffering 1` advice with the measured cost. Docs: [Streaming vs whole-image](../README_jxl_recompressor.md#streaming-vs-whole-image-what---buffering-1-costs-measured) with the full results and the cjxl version; `tools/buffering_benchmark.py` re-runs the measurement. Test: `tests/test_memory_workers.py::test_cap_hint_depends_on_effort`, which fails against the pre-fix code) |

---

## Round-47 — per-file exiftool timeouts, planning progress (2026-10-06)

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 478 | **A good file became an error when exiftool stalled under load, and the error blamed the codec.** Every per-file exiftool call (metadata copy, source-profile read, markers, thumbnail) ran with a fixed 15–180 s limit, while the codecs get 900 s. The scheduled MOBILE run of 2026-10-06 (17 workers at d=3 e=9 on 45 MP files, `G:` hard disk) lost twelve consecutive derivatives within 40 s of each other, about 3 minutes after they started, while throughput dropped from ~17 to 3–5 files a minute: a transient stall, not the files (same size as their neighbours, which converted). The recompressor reported each one as `codec timed out after 900s`, whatever had actually timed out — here exiftool at 60/120 s. No partial output was left. | all four backends | ✅ FIXED (new setting `EXIFTOOL_TIMEOUT`, defined as the script's codec timeout, used by all 52 per-file exiftool calls; the planning-time batch reads keep their per-batch limit. The recompressor's TIMEOUT line and error summary name the tool and the limit that fired: `exiftool timed out after 120s`. Test: `tests/test_exiftool_timeouts.py`, which fails against the pre-fix code) |
| 479 | **The planning phase was announced, but still silent for minutes.** #477 added the `Planning N file(s)` line and the closing `Planned in X` timings; in between, the encode records were read in exiftool batches of 400 with nothing logged, so a hard-disk run of 681 files still sat ~4 minutes on one line (the folder scan before it, by contrast, counts as it goes). | recompressor | ✅ FIXED (`Encode records: N/total read (Xs, ~Ym left)` after each batch, the estimate extrapolated from the rate so far, paced like the folder scan: quiet while it is fast, then at a growing interval capped at 60 s. Batches are now 100 files so the count moves every ~20–30 s on a hard disk; the extra exiftool starts cost ~0.14 s each, ~3.5 s over 3 327 files. Test: `tests/test_planning_progress.py`, the slow-disk case fails against the pre-fix code) |

---

## Round-46 — the recompressor's silent planning phase (2026-10-05)

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 477 | **The recompressor planned for minutes with nothing on screen.** Between `JXLs found: N` and the first `[n/total]` line it reads every source's encode record with exiftool, walks its boxes for a `jbrd` and checks the existing outputs, opening each file at least twice. On a hard disk that is ~0.15–0.25 s per file, and the scheduled MOBILE runs on `G:` sat silent for 105 s (681 files), 285 s (1 248) and 466 s (3 327): it looks like a hang. | recompressor | ✅ FIXED (a `Planning N file(s): ...` line announces the phase, and `Planned in X (encode records A, jbrd check B, output checks C)` reports where the time went; a batch-prompt wait is not counted. Measured on the same disk: 1 355 files planned in 3m58s, all of it the exiftool read of the encode records. The encoder and decoder logs showed no silent planning gap of 15 s or more and are unchanged. Test: `tests/test_planning_progress.py`, which fails against the pre-fix code) |

---

## Round-45 — subprocess without reader threads, the ignore-mode page size, logs out of the repository (2026-10-05)

The follow-up round to Round 44: #471's `_run_captured` (temp-file capture, no
`communicate()` reader threads) is extended to every remaining `subprocess.run`
call in the four backends and to the transcoder's `check=True` decode calls,
the encoder's `--multipage-mode ignore` records the page size so the memory cap
stops assuming the 60 MP fallback, and the test suite plus the real-photo
battery route their logs out of the repository with `JXLPHOTO_LOG_DIR`
(`tests/test_subprocess_capture.py`, `tests/test_log_dir.py` pin it). #476
corrects the *Start in* note the docs got wrong. Nothing here changes what the
tools convert; without the environment variable set, behaviour is identical.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 473 | **Codec calls still used `subprocess.run(capture_output=True)` — the Round-44 fix covered only `_run_exiftool_argfile` and the recompressor.** `capture_output` makes `communicate()` start reader threads (the #471 hang class) in every backend's djxl/magick/cjxl path, and the transcoder's `decode_to_image` ran three calls with `check=True` whose `CalledProcessError` handler kept the FIRST 200 characters of stderr — djxl's version banner — so the line that said what failed was cut off. | encoder, decoder, transcoder, recompressor | ✅ FIXED (every call goes through `_run_captured`, which now also accepts `input=` (written from the calling thread — stdin never starts a reader thread), so the `convert_one` stdin path keeps `--ram` behaviour; `_stderr_tail` is shared by the four parity-pinned copies and the codec error messages keep the LAST 200 characters; the three `check=True` calls in `decode_to_image` became plain `_run_captured` + `returncode` checks raising `RuntimeError("djxl: ...")`/`("magick: ...")`. The version probes (`_tool_version`, `_warn_if_libjxl_too_old`) keep `capture_output` deliberately — an unusable temp capture must fail the probe into "version unknown", never silently disable the libjxl 0.12 paths. Test: `tests/test_subprocess_capture.py` — the AST sweep `test_no_subprocess_call_outside_the_capture_helper` and the real-run `test_a_real_run_starts_no_reader_thread` fail against the pre-fix code) |
| 474 | **The memory cap read the fallback 60 MP in `--multipage-mode ignore`.** `convert_multipage`'s ignore branch never recorded a page's pixel count into `_PAGE_PIXELS`, so every ignore-mode worker was estimated at `_UNKNOWN_IMAGE_PIXELS` and `--workers` was reduced below what the real (small) pages need. | encoder | ✅ FIXED (the ignore branch records `imagewidth × imagelength` for page 0 like the other modes. Test: `tests/test_memory_workers.py::test_encoder_ignore_mode_records_page_pixels` — fails against the pre-fix code with a KeyError) |
| 475 | **The test suite wrote its logs into the repository.** `LOG_DIR` is computed at import relative to the script, and scripts run as subprocesses could not be redirected by monkeypatching — every test run grew `Logs\` next to the scripts (~25 700 files, synced by OneDrive), and `rejected_files.log` ignored the script's own `LOG_DIR` and sat in `SCRIPT_DIR / "Logs"` by name. | encoder, decoder, transcoder, recompressor, wrapper | ✅ FIXED (`JXLPHOTO_LOG_DIR` (environment variable) moves every log folder — set in `tests/conftest.py` at import time to a temp folder removed at session end, after `logging.shutdown()` closes the log files Windows would not let it delete (before any test imports a script; subprocesses inherit it) and by the real-photo battery's `run()`; `rejected_files.log` writes to `LOG_DIR`. Unset, behaviour is identical. Tests: `tests/test_log_dir.py` — each script's `LOG_DIR` in a subprocess with the variable set, `_log_rejected_file` under a monkeypatched `LOG_DIR`, and a suite-level check that the log dir is outside the repository) |
| 476 | **The scheduled-run docs explained *Start in* wrongly: they claimed a blank field "is where the logs then land".** Logs are relative to the SCRIPT folder, never to the working directory — what a blank *Start in* really does is start the task in `C:\Windows\System32`, where `py jxl_photo.py` cannot find the script and every run dies with `can't open file ...` and exit code 2, indistinguishable from "no such preset". | wrapper (docs) | ✅ FIXED (`docs/README_jxl_tools.md`'s *Start in* bullet and the manifest README's step 4 now say what happens — the `.cmd` example with `cd /d "%~dp0"` and its bullet were already correct) |

---

## Round-44 — memory (2026-10-04)

The scheduled MOBILE preset recompressed 45 MP JXLs at d=3 effort 7 with 30
workers. That distance/effort is the "whole image at once" path of libjxl 0.12:
each cjxl peaked at ~3.6 GiB, 30 of them (~107 GiB) did not fit the machine's
76.6 GiB commit limit, 314 files failed with `JxlEncoderProcessOutput failed` /
`WinError 1455`, and one worker hung forever when the MemoryError landed in the
`capture_output` reader thread's bootstrap (the run had to be killed by the
wrapper). `tests/test_memory_workers.py` pins both fixes.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 470 | **`--workers` was never limited by memory.** cjxl encodes the WHOLE image at once (2.5–8× the usual streaming peak) at effort 7 with distance ≥ 3, effort 8–9 with distance > 0.5, effort 10+, or `--buffering 0`; the run started the requested count regardless, so a large `--workers` on that path could exhaust the commit limit and fail file after file. | encoder, recompressor | ✅ FIXED (`_memory_capped_workers` estimates each worker's peak from the largest image and the settings and lowers the count to fit the memory the system can still commit times `WORKER_MEMORY_FRACTION` (0.8; 0 = off); the encoder reads each page's pixel count (`_PAGE_PIXELS`) and the recompressor reads width×height in its batched exiftool call. It logs `Memory: ...` and warns `--workers N reduced to K` with the `--buffering 1` remedy on the whole-image path. Tests: `tests/test_memory_workers.py`) |
| 471 | **A worker could hang forever before its subprocess timeout.** `capture_output=True` makes `communicate()` start two reader threads per call on Windows; under memory exhaustion a thread can die in its bootstrap (MemoryError) before it signals "started", and `Thread.start()` then waits with no timeout — `subprocess.run` never reaches its own timeout arm, so the manifest entry never returns (the 2026-10-04 run hung 60 min on one file until the wrapper killed the child). | recompressor (all four backends' `_run_exiftool_argfile` + the recompressor's codec calls) | ✅ FIXED (`_run_captured` captures stdout/stderr through temp FILES — no reader thread can be created, and a failed spawn raises OSError. Used by `_run_exiftool_argfile` in all four backends and by the recompressor's djxl/magick/cjxl calls. The other three scripts' codec calls still use `capture_output` — follow-up. Test: `tests/test_memory_workers.py::test_run_captured_starts_no_thread`, which monkeypatches `threading.Thread.start` to fail) |
| 472 | **A failed encode was logged without the line that said why.** Every codec error message kept the FIRST 200 characters of stderr, and cjxl prints its version banner and an `Encoding [...]` line before the failure — 97 of the 314 errors of the 2026-10-04 run were logged as just the banner. A bare `MemoryError` (empty message) was logged as an empty string, and exiftool's `Out of memory!` was not recognised as a memory failure. | recompressor | ✅ FIXED (`_stderr_tail` keeps the LAST 200 characters, CRLF folded, in the djxl/magick/cjxl/exiftool error messages of the encode path (`convert_one`, `_derive_pixels`; the parity-pinned `_decode_jxl_for_verify` keeps its copy's form); an empty exception message is recorded as its type name in `convert_one` and in the worker-crash handler; `"out of memory"` joins the signatures of the end-of-run memory hint — on that run's log the hint recognised only 215 of the 314 errors. Tests: `tests/test_memory_workers.py::test_memory_failures_are_recognised`, `::test_memory_hint_in_summary`) |

---

## Round-43 — the 261001 audit (2026-10-01)

The consolidated audit of the `--exclude-folders` feature (commit `59ec602`) and
the whole repo, from `261001_audit_consolidated.md` plus its second opinion
(`261001_audit_consolidated_AI2.md`). The headline is the last unbounded member
of the #419/#387 skipped-path provenance family: `--delete-skipped` in the
encoder and the decoder could delete a master on the strength of a same-named
output written from a different photo. The rest are the #432/#433 ports that
never reached their siblings, the run-scoped-global leak in all four children,
and a wrapper/manifest batch — most of it ours, in the just-committed feature.
The `tests/test_round43_*.py` files pin this audit.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 439 | **`--delete-skipped` certified a pre-existing output by existence+integrity, not by a provenance match (E-1/D-2, the #419 family's last two members).** The encoder's skipped path never read a marker at all — a valid, newer same-named JXL of ANOTHER photo (a camera name counter resetting across cards, or any existing JXL under `OVERWRITE=False`) certified deleting the master TIFF; the decoder read marker PRESENCE, not a match. #419 closed only the recompressor — exactly the sibling-port gap Appendix B named. | encoder, decoder | ✅ FIXED (the skipped branch now requires a provenance MATCH: the encoder batch-reads the outputs once (`_skipped_archive_proof` + `_provenance_ok`) and the decoder requires `_markers_match(..., PROVENANCE_CHECK)`; an unreadable, absent or foreign marker fails CLOSED and the source is KEPT. Design: a legacy markerless archive is KEPT with a healing hint (re-encode, or `--provenance adopt` in a collapsing mode) — it is never silently overwritten or deleted; a whole folder moved with the default `--provenance path` stops matching, so `--provenance content` is the remedy. The dry-run preview runs the SAME predicate, so it can no longer promise a deletion the gate refuses. Tests: `tests/test_round43_encoder_gate.py`, `tests/test_round43_decoder_gate.py`) |
| 440 | **The delete confirmation was charged on an empty / all-skip plan (the #432 port).** A no-TTY re-run of an already-archived folder with `--delete-source` (no `--delete-skipped`) has a plan of pure skips — nothing would be deleted — yet the HHMM/yes token was demanded, stdin was EOF, and the run exited 3 forever. #432 had fixed only the transcoder and the recompressor. | encoder, decoder | ✅ FIXED (`_plan_would_delete_source` (encoder) and `_plan_touches_sources` (decoder) charge the prompt only when the plan can actually delete; fail-closed — any item this run would write, or a deletion-eligible skip under `--delete-skipped`, keeps the prompt armed, and `--delete-confirm-off` is unchanged. Tests: `tests/test_round43_encoder_gate.py`, `tests/test_round43_decoder_gate.py`) |
| 441 | **`--export-marker ""` silently kept the default (the #433 port).** `if args.export_marker:` treated an explicit empty string (export NOTHING) as absent, so the encoder and the decoder ran with `_EXPORT` while the recompressor and the transcoder honoured the empty marker. #433 had fixed only those two — and the first pass of this round ported it to the encoder alone, missing the decoder (caught in review). | encoder, decoder | ✅ FIXED (`is not None`, mirroring `--export-subfolder`; the empty marker then matches nothing, fail-closed via `_marker_matches`, and the decoder's next in-process run gets the script setting back. Tests: `tests/test_round43_encoder_gate.py`, `tests/test_round43_decoder_gate.py`) |
| 442 | **CLI-mutated run-scoped globals leaked one-way in all four children.** `main()` assigned `DELETE_SOURCE`/`DELETE_CONFIRM`/`DELETE_SKIPPED`/`OVERWRITE`/`TEMP2_DIR`/`PROVENANCE_CHECK`/`EXPORT_MARKER` and friends only when their flag was passed, so a second in-process run inherited the first run's armed delete state (and `--staging` leaked `TEMP2_DIR`). It was also the cause of the round-37/40 cross-file test failures (`dec.DELETE_SOURCE` left armed). #431 had fixed only the encoder's counters. | encoder, decoder, transcoder, recompressor | ✅ FIXED (the encoder, the recompressor and the transcoder reset every run-scoped global at `main()` entry to an import-time `_RUN_DEFAULTS` snapshot of the settings at the top of the script — never to hardcoded literals, so a setting the user edited in the file (`EXPORT_MARKER`, `DELETE_CONFIRM`, `TEMP2_DIR`, ...) stays in force; the first pass of the transcoder fix assigned `"_EXPORT"`/`"path"`/`True` literally and was corrected in review. The decoder restores, at each entry, only the values a previous run actually CHANGED (`_prev_run_globals`). The suite-wide autouse fixture `tests/conftest.py::_isolate_run_globals` snapshots and restores every child module's run-scoped globals around each test and clears `_tool_version`'s cache before and after it. Tests: `tests/test_round43_encoder_gate.py`, `tests/test_round43_decoder_gate.py`, `tests/test_round43_transcoder_fixes.py`, `tests/test_round43_recompressor.py`) |
| 443 | **The transcoder's `--dry-run` spawned `cjxl --version`.** `_warn_distance_clamp(args.distance, _min_effective_distance("cjxl"))` evaluated the floor eagerly in `cmd_convert`/`cmd_auto`, so every invocation — including a simulation — ran the version probe (up to 10 s on a slow or antivirus-scanned exe) and broke the "a dry run runs no subprocess" contract. A module-wide `_tool_version` cache warmed by earlier tests masked it in the full suite. | transcoder | ✅ FIXED (the floor is resolved only on a real run: `--dry-run` spawns nothing and skips the clamp warning, while a non-dry run warns exactly as before; the regression is pinned order-independently by clearing the cache in the test fixture. Test: `tests/test_round43_transcoder_fixes.py`) |
| 444 | **`-d 0 --force-convert` JPEG (jbrd) outputs never recorded checksums.** At distance 0 a JPEG goes through `encode_to_jxl` with cjxl's default `--lossless_jpeg=1` (a jbrd container) but, unlike `encode_one_transcode`, never called `store_md5_db`/`store_jxl_self_hash_db`; a second run in a collapsing mode with `--delete-source` then failed closed with the misleading "no checksum to prove it (was it written with --no-md5?)". | transcoder | ✅ FIXED (`encode_to_jxl` stores the source md5 and the JXL self-hash exactly like the transcode path, honouring `--no-md5`; `process_group_convert` redistributes the staged checksums to the destination like `process_group_transcode`. Tests: `tests/test_round43_transcoder_fixes.py`) |
| 445 | **`cmd_auto` silently ignored `--icc-profile`/`--to-srgb` for JPEG/PNG → JXL encode groups.** `encode_to_jxl` has no ICC conversion step, and `cmd_auto` warned only about ignored `--resize-*`/`--sharpen` (never about the ICC flags), so `--to-srgb` on a JPEG-only folder encoded lossless while appearing to honour it. | transcoder | ✅ FIXED (warns once, mirroring `cmd_convert`'s to_jxl warning and `cmd_auto`'s own resize/sharpen warning; a decode/lossy-only run that does honour the profile stays silent. Test: `tests/test_round43_transcoder_fixes.py`) |
| 446 | **A folder-preserving overwrite of an output whose provenance names a different origin was silent.** In modes 1/3 the overwrite path replaces an existing output with no provenance check — the #419 gate only covers `status == "skipped"` — so an output belonging to another origin could be overwritten without a word. | recompressor | ✅ FIXED (warn-only BY DESIGN: `_warn_foreign_overwrite` batch-reads output and source markers and logs a loud warning when they name different origins, then proceeds — on the overwrite path the source is authoritative (the smart-sync contract regenerates it) and a block would refuse every legitimate re-encode; a markerless or matching output stays silent. Test: `tests/test_round43_recompressor.py`) |
| 447 | **Mode-8 multi-page (`jxlphoto-mpg`) groups were replaced page-by-page with no group veto.** The in-place path built `deletables = [it for it in items if not it["in_place"]]`, so each sibling was replaced independently and a failed (or policy-skipped) page still let its siblings be replaced — contradicting the README's "no page is deleted" promise. | recompressor | ✅ FIXED (`_hold_incomplete_in_place_groups` holds every runnable page of a group when a sibling is policy-skipped; at conversion time a group's pages wait until the LAST sibling settles and are then replaced together, or — when any page did not convert — none of them, temps discarded. Only group pages wait: every other in-place file is replaced the moment it settles. The first pass deferred EVERY in-place file to the end of the run — a whole tree's verified re-encodes on disk at once, all work lost and the temps orphaned on Ctrl+C — and was corrected in review; an interrupt now also removes the temps of groups still waiting. Tests: `tests/test_round43_recompressor.py`) |
| 448 | **`_counter["done"]` was never reset between in-process runs.** `_reset_abort()` cleared the delete stats but not the module progress counter, so a second `main()` in the same process started at `[N+1/total]` (the encoder and decoder already zeroed theirs). | recompressor | ✅ FIXED (`main()` zeroes `_counter["done"]` at entry. Test: `tests/test_round43_recompressor.py`) |
| 449 | **`_decoded_in_original_space` returning `None` fell through to pasting the original ICC.** If djxl wrote neither `--icc_out` nor `--orig_icc_out` (an old or odd build), a lossy ICC-blob JXL took the paste-the-original-ICC path — exactly the linear-sRGB trap — behind a DEBUG line, with only `_warn_if_libjxl_too_old` as a safeguard. | decoder | ✅ FIXED (fail-CLOSED: the roundtrip refuses with an explicit libjxl ≥ 0.11.2 / `icc_out` requirement instead of pasting, so a wrong TIFF is never written and the delete gate never fires. Test: `tests/test_round43_decoder_gate.py`) |
| 450 | **Dead `_pre_identity` machinery in the decoder.** `_promote_local` rewrites `write_path` to a uuid `.tmp` immediately, so the pre-identity snapshot condition was unreachable and its cleanup branches were dead code — documenting a protection that did not exist and inviting a regression if the order were changed. | decoder | ✅ FIXED (the dead machinery is removed; the uuid-temp + atomic `os.replace` design is what protects the pre-existing file. Test: the round-43 decoder suite `tests/test_round43_decoder_gate.py`, which drives `process_group`) |
| 451 | **`_delete_stats["kept"]` mixed per-group and per-source units.** The "final missing / never left staging / failed integrity" branches counted per GROUP while the markerless-skipped / incomplete-group / unread-marker branches counted per SOURCE, so the summary line "kept by a gate: N" (documented as files) mixed units. | decoder | ✅ FIXED (every branch counts per SOURCE. Test: `tests/test_round43_decoder_gate.py`) |
| 452 | **Legacy group-id adoption compared sibling names case-sensitively.** `_parse_output_page_suffix(f.stem)[0] == tiff.stem` was a raw comparison while the stale-split check normcases; on Windows a recased sibling (`scan_page2.jxl` vs `Scan.tif`) failed the candidate test, the re-encoded page was stamped with a new id, and the archive split into two truncated groups — the exact failure #318 heals. | encoder | ✅ FIXED (normcase both sides, like the stale-split check. Test: `tests/test_round43_encoder_gate.py`) |
| 453 | **`read_existing_description` parsed exiftool's `-s` output with a line-prefix filter and colon-split heuristics.** The audit (E-4) reported a caption starting with `[minor]`/`[major]`/`Warning:` being dropped; with the real tool that does not reproduce — `-s` prints `Description : value`, so the line never starts with the caption. The first pass of the fix assumed `-s` printed the bare value and returned the line verbatim, seeding the TAG NAME into every new `dc:Description` — passed by the mocked tests, caught in review against real exiftool. | encoder | ✅ FIXED (`-s3`, which prints the bare value; no prefix filter, no colon split — the tool's warnings are on stderr. Pinned by a real-exiftool test that reads `[minor] dust on scan` / `Captured: autumn 1958` back verbatim, and the stubbed tests assert the `-s3` argument. Test: `tests/test_round43_encoder_gate.py`) |
| 454 | **The manifest collision walk applied `--exclude-folders` in directions whose child never receives the flag.** `_excl_names` was computed per row and applied in `_resolve_all` without a direction gate, while `_build_manifest_entry_cmd` emits `--exclude-folders` only for tiff↔jxl. A stale `last_exclude_folders` (saved by a TIFF run, replayed top-level and inherited by every row copy) shrank the walk below the recompressor/transcoder's real file set, hiding a REAL cross-entry collision; replaying it in every direction also raised the spurious "ExcludeFolders ... IGNORED" warning on presets that never asked. | wrapper | ✅ FIXED (the walk fills `_excl_names` only for `(origin, dest) in {('tiff','jxl'), ('jxl','tiff')}`, mirroring the builder, and the session replay carries `last_exclude_folders` only for those directions — killing both the hidden collision and the spurious warning. Test: `tests/test_round43_wrapper.py`) |
| 455 | **The `--exclude-folders` feature-fix batch (F-2..F-8).** F-2: the #297-class test pinned the same exclusion value in the monkeypatch and the workflow, so it could not fail (monkeypatch dropped). F-3: the non-rich wizard prompt ignored its displayed default, so Enter dropped a saved exclusion the docs say is reused. W1-3: `_wizard_select_files` wrote the answer straight into `self.config.config.last_exclude_folders` mid-wizard, so a cancelled wizard persisted the exclusion — violating the #319f staging invariant (now staged on the workflow only). F-4: the legacy no-Mode collision branch did not filter while the child received `--exclude-folders` (a phantom abort); it now shares the direction-gated filter. F-5: a `;`-only / whitespace-only ExcludeFolders cell was an explicit removal; it is now empty-cell semantics (keeps the run's value). F-6: `_session_number_error` only checked the type; it now rejects `\`/`/` paths and requires folder NAMES, refusing at replay (the #319e pattern). F-7: `_exclude_folder_warned` was per menu session, so a second unsupported-direction run stayed mute; it now resets per run as documented. F-8 (the "Excluding folders" cross-reference/indent nit) is docs-only and not part of this fix. | wrapper | ✅ FIXED (Tests: `tests/test_round43_wrapper.py`; F-2 in the updated `tests/test_exclude_folders.py`) |
| 456 | **Hand-edited `last_origin_format`/`last_dest_format` silently routed to the wrong child.** `_session_number_error` never validated the two fields that choose the script: `"Tiff"` (capital T) is truthy, so the `or "tiff"` fallback never fired, every `== 'tiff'` comparison was False, the run routed to the jxl→jpeg branch, and the panel still showed "Source: TIFF / Destination: JXL" (the display uppercases) — indistinguishable from a correct choice, with a run that "succeeded" doing zero conversions. | wrapper | ✅ FIXED (refused at session validation against the known format set — refuse-not-default, the #319e pattern. Test: `tests/test_round43_wrapper.py`) |
| 457 | **A filled `ExportMarker`/`ExportJxlFolder` on a row with an explicit Mode ∉ {6,7} was accepted but dead.** Per-row validation refused `ExportSubfolder` on Mode ≠ 7 yet accepted the other two export columns on any explicit Mode; the builder emitted the flags, but the child's finder in modes 0-5 never consults them. The confirmation panel advertised a scope the child never applied — dangerous with delete, where the user believes a run was limited to `_PRINT`. | wrapper | ✅ FIXED (refused like `ExportSubfolder`, fail-closed; a Mode-less legacy row still accepts. Test: `tests/test_round43_wrapper.py`) |
| 458 | **A commented manifest row with an invalid Mode cell refused the whole manifest.** The Mode cell was parsed before the comment check (the Direction cell was correctly skipped), so `# old row,dest,9.5,dir` aborted the load. | wrapper | ✅ FIXED (comment rows are fully inert; a real row with a fractional or out-of-range Mode still refuses. Test: `tests/test_round43_wrapper.py`) |
| 459 | **The wizard's resize questions accepted `nan`/`inf`/negative values the manifest regex refuses.** `_ask_output_shaping` used raw `float()`/`int()`: `nan`/`inf`/negative percent and non-positive long/short edges were emitted verbatim and failed per file in the child instead of refusing up front. | wrapper | ✅ FIXED (validated the same way as `_MANIFEST_RESIZE_RE` — re-prompt on bad values, while unparseable text still disables resize. Test: `tests/test_round43_wrapper.py`) |
| 460 | **Auto Mode / manifest-generator counts included the recompressor's own output folders and its configured `EXPORT_JXL_FOLDER`.** The mode-6 filter knew only the decoder's names (`16b_tiff`/`tiff_16bits`/`converted_tiff`), so a jxl2jxl preview over an export folder with a past run counted folders the child filters out — the #269/#297 over-count class, fixed only in `_count_origin_files`. | wrapper | ✅ FIXED (`_mode6_preview_skips` asks the recompressor's own `_is_own_output_path` — its output names, its configured `EXPORT_JXL_FOLDER`, the `_JXL_small` suffix — and ONLY for jxl→jxl: the first pass applied those names in every direction, so a jxl→tiff preview under-counted the JXLs the decoder really decodes inside `JXL_small/` and could drop an export folder from a generated manifest (caught in review). Below the root only. Tests: `tests/test_round43_wrapper.py`) |
| 461 | **The collision scan modelled `--rename-from` where the child ignores it.** The scan resolved every jxl→jpeg/png row with rename, but the builder emits the flags only for `jxl_to_jpeg_auto`/`force`/`png`: `jxl_to_jpeg_lossless` never renames and in `auto` a jbrd file is recovered under its original stem. Guard and run disagreed — a silent overwrite (two rows renamed apart that the child writes to the same name) and a refused legitimate run. | wrapper | ✅ FIXED (rename is now refused up front on `jxl_to_jpeg_lossless`, as resize/sharpen already were; in `auto` the scan probes `has_jbrd_box` per file and keeps the original stem for jbrd files. Test: `tests/test_round43_wrapper.py`) |
| 462 | **The derivative-in-place guard read raw manifest modes, not the resolved ones.** `_derivative_in_place_rows(manifest_entries)` saw `Mode=None` on a legacy row whose Destination == Source resolves to mode 0/in-place, so the guard missed it and the run reached the child's exit 2 mid-manifest — after the HHMM token was charged. | wrapper | ✅ FIXED (iterates `resolved_entries`, like the other guards. Test: `tests/test_round43_wrapper.py`) |
| 463 | **A child exiting 130 (SIGINT) was an ordinary failure and the manifest kept launching entries.** Only `rc == 2` and `rc == -1` were fatal; 130 (the recompressor's documented Ctrl+C path) fell into the `else` and the loop continued — an interrupt relaunched children instead of stopping them. | wrapper | ✅ FIXED (130 joins `{2, -1}` as stop-everything. Test: `tests/test_round43_wrapper.py`) |
| 464 | **The abort recap header's buckets did not sum to the total.** Not-started entries counted in `len(entry_reports)` but in no bucket, so a 5-row run aborted at #2 read "5 entries - 1 ok, 1 with failures, 0 cancelled". | wrapper | ✅ FIXED (a separate "N not started" bucket; the parts now sum. Test: `tests/test_round43_wrapper.py`) |
| 465 | **Duplicated helpers were unpinned, defeating the "fix in ALL copies" rule.** `_provenance_marker_args` (encoder/decoder/transcoder), `_read_derived_markers_batch`, `_capture_output_identity` and `_delete_partial_if_written` (transcoder/recompressor) were byte-identical duplicates absent from `SHARED_HELPERS`, so deleting a marker line from one copy left the suite green. | tests | ✅ FIXED (all four added to `SHARED_HELPERS`; `_derivative_metadata_args` documented as a deliberate divergence — different signatures, and only the recompressor has `--output-icc` — and `_move_dest_from_staging` remains unpinnable (nested, with same-name twins). Test: `tests/test_helper_parity.py`) |
| 466 | **The scan-progress behavior contract never ran against the recompressor.** `BACKENDS = [enc, dec, tr]` omitted the recompressor, which defines the same `_scan_state`/`_scan_tick`/`_scan_done` and wires them in `_iter_jxls`/`find_jxls_recursive`, so the silent-25-second-freeze regression the test exists to prevent was behaviorally untested for 1 of 4 backends. | tests | ✅ FIXED (the recompressor is added to `BACKENDS`. Test: `tests/test_scan_progress.py`) |
| 467 | **Export marker and output-folder names were shadowed by literal copies in the wrapper.** The cmd builders passed `--export-marker` only when it differed from `"_EXPORT"`, so a child whose `EXPORT_MARKER` was edited at the top of its script anchored on a DIFFERENT marker than the one the wrapper detected modes and counted files with; and `_export_folder_name` hardcoded `16B_TIFF`/`16B_JXL`/`16B_JXL_small`/`JXL_jpeg`/`JPEG_recovered`, so the delete panel announced the shipped folder name instead of the one an edited script really writes. | wrapper | ✅ FIXED (the wrapper's marker is ALWAYS passed — every child accepts the flag; `_export_folder_name` reads each child's own `EXPORT_*_FOLDER` setting via `_child_setting`, the shipped names surviving only as the fallback when a child cannot be imported. Tests: `tests/test_round43_wrapper.py`, `tests/test_manifest_export_columns.py`) |
| 468 | **Every JPEG/PNG → JXL `--force-convert` run crashed after converting (regression of #444, never released).** #444 made `encode_to_jxl` return the source md5 and the JXL self-hash as two extra tuple members, but `cmd_convert`'s summary loop still unpacked four names: the run raised `ValueError` right after its last file converted — before the summary and the delete gate. The stubbed tests called `encode_to_jxl` alone; the AGENTS.md rule "list every caller before changing a function's signature" was not followed. Caught by the real-photo battery before v2.5.0. | transcoder | ✅ FIXED (the loop reads the result by index, like every other consumer. Test: `tests/test_round43_transcoder_fixes.py::test_real_force_convert_d0_run_completes`, REAL cjxl, the whole script as a subprocess — fails against the pre-fix code) |
| 469 | **The manifest load note said an empty cell meant "not applied" for every option column.** True only for the five derivative columns; an empty `Export*` or `ExcludeFolders` cell keeps the run's value — the opposite. A tiff2jxl manifest with the new columns (all empty, behaviour unchanged) printed that its exclusion and export settings were "not applied". | wrapper | ✅ FIXED (the note names each family with its own empty-cell meaning, and ExcludeFolders' `-`. Tests: `tests/test_manifest_export_columns.py`) |

---

## Round-42 - the lossy ICC-blob decode (2026-09-26)

The open bug the colour measurements of 2026-09-25 ended with: a profile whose
tone curve is a TABLE (ROMM with its linear toe, eciRGB v2, scanner LUTs) has
no native JPEG XL form, so a lossy cjxl stores the whole ICC blob and djxl
returns the pixels in LINEAR sRGB - and three places in the toolkit pasted or
assigned the original ICC on those pixels. Full measurement tables:
`docs/jxl_color_internals.md`, "Lossy JXL with an ICC blob".

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 437 | **A lossy JXL carrying a whole ICC blob decoded with wrong colours, logged as OK.** The decoder's Roundtrip mode pasted the XMP ICC on djxl's linear-sRGB output (15.4 dB on the ROMM-toe test photo, vs 51.9 dB for a correct float decode + conversion); the recompressor's `_derive_pixels` and the transcoder's `_source_profile_args` made the same mistake in every derivative/colour conversion of such a master; and the encoder's cautious test only checked the mean brightness, so a table-curve profile could slip through as "embed" | decoder, recompressor, transcoder, encoder | ✅ FIXED (the case is detected from djxl itself: `--icc_out` vs `--orig_icc_out` on the SAME decode are byte-identical in every correct case and differ only here - shared `_djxl_icc_args`/`_decoded_in_original_space`, parity-pinned in all four scripts. Roundtrip then decodes to a float PFM and CONVERTS from djxl's profile to the original one (alpha, not colour-managed, comes from the integer decode; no magick on PATH fails closed, so a wrong TIFF is never written and the delete gate never fires). The derivative paths switch their magick input to the float PFM with djxl's own profile assigned, and a keep-the-space derivative is converted back to the original ICC instead of being re-assigned linear sRGB; an ICC blob with an alpha channel is refused there. The cautious test refuses "embed" for a lossy ICC blob whatever the brightness, and the icc_cache key gained `:t=2` so every profile is retested once. Tests: `tests/test_icc_blob_decode.py` + `tests/_icc_fixtures.py` (a ROMM-toe profile built from scratch) - 14 real-codec tests, the six bug-facing ones verified failing against the pre-fix scripts (bug path 15.3 dB, fixed 52.4 dB on the fixture; blob derivatives at parity with the native-path control) and Elle-g2.2/"skip" controls byte-identical to before) |
| 438 | **The same bug on GREY masters, in the derivative paths.** A grey master with a table-curve grey profile (Photoshop "Dot Gain"-style, scanner LUTs) also decodes to LINEAR grey, but the #437 derivative fix only covered RGB: the recompressor encoded djxl's linear grey and kept the copied XMP ICC (a later decode pasted it on those pixels), and the transcoder delivered the PNG/JPEG in djxl's linear grey instead of the master's profile (8-bit linear bands). Measured on the fixture: 14.7 dB off | recompressor, transcoder | ✅ FIXED (the grey blob case takes the same float PFM path and converts back to the file's own grey profile - djxl's `--orig_icc_out`, always single-channel; grey is still never colour-converted to `--output-icc`. The decoder already handled grey. Tests: 4 grey real-codec tests in `tests/test_icc_blob_decode.py` (`grey_toe_icc` in `_icc_fixtures.py`); the three derivative ones verified failing on the pre-fix scripts) |

---

## Round-41 — resize/sharpen round (2026-09-25)

The output-shaping round: `--resize-long/-short/-percent` and `--sharpen
none|screen|print` on the transcoder's JXL → JPEG/PNG direction and on the
recompressor's derivatives. The first fix below is an independent colour bug
found while measuring the new pipeline against real photos.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 436 | **A colour conversion could silently re-tag instead of converting (trap B1).** For a JXL encoded as sRGB, djxl writes a PNG with an `sRGB` chunk and NO `iCCP`; `magick -profile <target>` then ATTRIBUTES the target profile to already-sRGB pixels instead of converting from them. Measured on a synthetic saturated gradient (IM 7.1.2 Q16-HDRI): the output was identical to a plain assignment (PSNR 120) and 35.7 dB away from the correct conversion — every `--to-srgb`/`--icc-profile` delivery of an sRGB-encoded master was wrong in silence. The recompressor already assigned the source profile explicitly; the transcoder had only ever been exercised against ProPhoto/XMP masters, where `_copy_metadata`'s CreatorTool blob masked the hole | transcoder | ✅ FIXED (`_source_profile_args()` ported from the recompressor's rule — XMP CreatorTool ICC > the decoded PNG's `iCCP` > its `sRGB` chunk > refuse to guess — and prepended to the target profile in both magick branches; the output must now carry its profile (`iCCP` for PNG, `ICC_Profile:ProfileDescription` for JPEG) or the file is an error. The three helpers were added to `SHARED_HELPERS`. Test: `tests/test_transcoder_source_profile.py`, real codec — PSNR ≥ 60 dB against the correct conversion, < 50 dB against a plain re-tag; verified failing against the pre-fix script) |

---

## v2.2.0 — the distance floor is per cjxl version (2026-09-24)

Re-measured at the user's request: the "floor at 0.05" documented since v1.9.0
was measured on cjxl 0.12 only. libjxl 0.12 added it
([PR #4238](https://github.com/libjxl/libjxl/pull/4238): below 0.05 the DC
coefficients leave `int16` and the bitstream leaves Level 5); cjxl 0.11.2 clamps
only below 0.01.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 435 | **The lossy distance floor was hard-coded at 0.05 for every cjxl.** Measured on two real 16-bit photos: cjxl 0.12.0 writes byte-identical files from `--distance 0.005` to `0.05`, but cjxl 0.11.2 only merges 0.005 and 0.01 — 0.02/0.03/0.04 are real steps (d=0.01: 60.4 dB PSNR vs 51.7 dB at 0.05, 1.75× the size). On 0.11 the encoder/recompressor/transcoder warned that 0.02 "behaves exactly like 0.05" (false), the encoder's space preflight modelled a 0.05 file for a 0.02 request, and the recompressor's `_classify` read a 0.05 request over a real d=0.02 source as "same distance" (policy copy/ask instead of a legitimate shrink) | encoder, recompressor, transcoder | ✅ FIXED (`_min_effective_distance(exe)`, parity-pinned in all three backends: 0.05 for cjxl ≥ 0.12 or an unknown version, `_MIN_EFFECTIVE_DISTANCE_PRE_012 = 0.01` before it. `_warn_distance_clamp` takes the floor as a parameter; `_classify(..., floor=)` defaults to 0.05 and `main()` passes the installed cjxl's. The record does not say which cjxl wrote a source, so an old d=0.02 file under 0.12 still reads as "same distance" — the conservative side. Tests: `tests/test_distance_floor.py`, including a real-codec check that the detected floor matches the installed binary, run against cjxl 0.11.2 and 0.12.0) |

---

## Round-40 audit (2026-09-23)

The fifth audit of v2.1.1_beta1, from `bug_report_260923.md`. Sixteen fixes in
two batches: batch A below (419-423) covers the high/medium findings, batch B
(424-434) the low-severity ones. Headline: the recompressor could delete
an original JXL under `--delete-skipped` on the strength of a valid, newer,
same-named output written by an UNRELATED photo — the only reproduced data loss
of the audit, and it happened in the folder-preserving modes (1/3) that never
had a provenance gate. The other three: `--repair-jbrd` gave up after stripping
one marker pair, leaving repairable files reported STILL BROKEN; the decoder
treated an ordinary photo whose stem ends in `_thumbnail` as a reduced-resolution
thumbnail under `--no-reconstruct-multipage`; and the dry runs still labelled
would-SKIP pairs as conversions (the encoder's #409 fix had not reached the
decoder, and the transcoder/recompressor never applied it to the per-file tag and
topline).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 419 | **`--delete-skipped` deleted a source on the strength of an unrelated same-named output (real data loss).** For `status == "skipped"` with `action == "convert"` the only gate in the non-collapsing modes was `exists() + _verify_jxl_integrity`; the provenance gate ran only when `_run_collapses_structure()` was true (modes 0-with-output/2/4-8). Modes 1/3 deleted the source even when the pre-existing output was a valid, newer archive of a DIFFERENT photo | recompressor | ✅ FIXED (the skipped-convert path in `_delete_gate` now batch-reads the `jxlphoto-src`/`jxlphoto-srcsum` markers of output and source — one exiftool call for the whole run — and requires `_markers_match(..., PROVENANCE_CHECK)`; an unreadable/absent marker fails CLOSED, keeping the source. A skipped COPY is still proven byte-for-byte by the MD5 gate. The dry-run `--delete-skipped` preview mirrors the new gate, so a refused delete is no longer counted as "would delete". The README documents the new proof and its fail-closed behaviour) |
| 420 | **`--repair-jbrd` stripped only the last marker pair.** `_read_source_markers_batch` keeps only the LAST `jxlphoto-src`/`srcsum` value, and the strip routine removed exactly that pair and checked the same id — a second pair with a different id survived, the reconstruction still failed, and a repairable file was reported STILL BROKEN (defeating `--auto-repair-jbrd` too) | transcoder | ✅ FIXED (a local `_read_all_source_marker_values` returns EVERY marker value; `_strip_provenance_markers` removes one `-XMP-dc:Relation-=<token>` per distinct value and the post-check asserts NO `jxlphoto-src`/`srcsum` token remains. `_read_source_markers_batch` is untouched, so the pinned helper parity holds) |
| 421 | **A normal photo named `*_thumbnail` decoded as a thumbnail under `--no-reconstruct-multipage`.** `_has_internal_markers` is true for ANY `jxlphoto-*` marker — and `jxlphoto-depth` is written to every encoder output — so the filename suffix decided the page role alone: `photo_thumbnail.jxl` became SubFileType=1, and with `--thumbnail-handling ignore` nothing was written at all | decoder | ✅ FIXED (the suffix is trusted only when the file also carries a `jxlphoto-page`/`jxlphoto-group` marker — a legacy split page; a standalone with only depth/grayscale decodes as an ordinary photo, mirroring the reconstruction branch. `_has_internal_markers` is left intact; docs updated) |
| 422 | **Dry runs labelled would-SKIP pairs as conversions** (recompressor + transcoder `cmd_transcode`/`cmd_convert`/`cmd_auto`). The per-file tag and the `ok`/`skipped` topline counted the planned action, not the SKIP `should_process`/`_would_skip` would report, so a simulation over a folder with existing outputs was an upper bound the real run never reached — and the wrapper sums those toplines | recompressor, transcoder | ✅ FIXED (all four previews apply the same skip predicate the worker uses, log `DRY \| SKIP (exists/up to date)` and count the pair as skipped, not converted) |
| 423 | **`cmd_auto` counted provenance-refused pairs in `ok`** — `ok=len(all_pairs)` used the pre-`_provenance_filter` list (bug #15); **and the decoder's dry-run topline ignored smart-sync / existing-output skips**, so `ok=1, skipped=0` where the real run reports `ok=0, skipped=1` (the encoder's #409 fix never reached the decoder). Contaminated the wrapper's manifest recap, which sums the toplines | transcoder, decoder | ✅ FIXED (cmd_auto reports the post-filter per-group tally; the decoder's dry run computes `_sync_skips` with the existing `_would_skip_group`, subtracts them from `ok` and adds them to `skipped`, excluding provenance-refused groups) |

Batch B — the audit's LOW-severity items (report items #6–#22; #15 was folded
into 423 above). Left for a later round by design: #8, #12, #13, #14, #20, #23
and the wrapper minors W1–W3.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 424 | **A single-page TIFF whose only page is SubFileType=4 (MASK) lost the role on round-trip** — the `jxlphoto-subfiletype` writer was gated on `page_idx > 0` and the group block only ran for multi-output groups, so the JXL carried no marker and the decoder wrote SubfileType=0 back (also under `--multipage-mode ignore`) | encoder | ✅ FIXED (page 0's marker is written whenever the subfiletype differs from the role default; real-codec round-trip test proves SubFileType=4 survives) |
| 425 | **Spurious `Output outside input tree` warning for a single-FILE run in decoder modes 4/5** — the anchor was the file's own parent, whose designed output IS a sibling; the encoder's item-29 fix never reached this copy | decoder | ✅ FIXED (single-file input anchors on the parent's parent, mirroring the encoder) |
| 426 | **`_verify_tiff_integrity` only force-decoded the LAST page** — external damage in an earlier page of a multi-page TIFF passed the delete gate | decoder | ✅ FIXED (every page is decoded; decoder-only helper, no parity impact) |
| 427 | **`_preflight_space` TOCTOU: `stat()` without a guard after `exists()`** — a source vanishing between the plan and the staging estimate escaped `main()` as a raw traceback; `convert_one`'s error handler re-`stat()`ed a vanished source out of its own except block | recompressor | ✅ FIXED (both sites guard OSError, mirroring the first preflight loop) |
| 428 | **`--provenance` silently inert without `--delete-source` (transcoder)** — the recompressor's round-39 #413 warning never reached this copy | transcoder | ✅ FIXED (same explicit warning, same condition) |
| 429 | **The output positional was silently discarded in transcoder modes 3-8** (mode 1 already warned) — parity gap with the recompressor, which warns in every non-0/2 mode | transcoder | ✅ FIXED (warning mirrored to every applicable mode) |
| 430 | **The encoder's `reorder_jxl_boxes` lacked the `OverflowError` guard** its transcoder/recompressor copies carry for a re-headered size-0 box near 4 GiB | encoder | ✅ FIXED (guard ported; the three copies are identical again. The helper stays out of `SHARED_HELPERS` — the parity test's normalisation does not cover it) |
| 431 | **The encoder never reset per-run module state** — a second run in the SAME process inherited the progress counter, discard counters and the discard source sets (fail-closed: KEEP, never a wrong delete) | encoder | ✅ FIXED (`main()` resets all per-run state, mirroring the decoder) |
| 432 | **The delete confirmation was charged on an empty / all-skip plan** — a no-TTY re-run of an already-archived folder with `--delete-source` (without `--delete-skipped`) asked for a token it could not answer and exited 3 forever, deleting nothing | transcoder, recompressor | ✅ FIXED (the prompt only fires when the plan actually holds a deletion; fail-closed — any doubt still prompts; `--delete-confirm-off` behaviour unchanged, so the wrapper is unaffected) |
| 433 | **`--export-marker ""` silently kept the default** — `if args.export_marker:` treated an explicit empty string (export NOTHING) as absent | recompressor, transcoder | ✅ FIXED (`is not None`, mirroring `--export-subfolder`; the empty marker then matches nothing, fail-closed via `_marker_matches`) |
| 434 | **`_parse_encode_params` was dead code** — superseded by `_read_encode_params_batch`; only a test still called it | recompressor | ✅ FIXED (function removed; the test now exercises the batch reader) |

Regression tests: `tests/test_audit_round40.py` (18 tests, all mocked) plus three
real-codec tests in `tests/test_audit_round36.py` (#1 encode/decode,
#2 recompressor delete-skip, #3 multi-pair repair; skipped without
cjxl/djxl/exiftool). Proven against the pre-fix code (`git show HEAD:<script>`
copies run from a temp dir): the four positive controls pass and all fourteen
regression tests fail; the three real-codec tests fail as well (the #3 one with
`assert 'broken' == 'repaired'`). Batch B: `tests/test_audit_round40b.py`
(21 tests), two #9 tests in `tests/test_audit_round30.py` and one real-codec
#6 test in `tests/test_audit_round36.py`; proven against the same HEAD
extraction — 16 failed / 5 passed (positive controls), the #9 pair fails, and
the #6 real-codec test fails.

---

## Round-39 audit (2026-09-21)

Fourth audit of v2.1.1_beta1 — two independent reports (`20260921_audit2.md`,
`20260921_audit3.md`) consolidated into `20260921_audit_consolidated.md` with
every claim re-verified against the working tree (five reproduced by execution
with cjxl/djxl 0.12.0 + exiftool 13.59). 34 findings. Headline: `--force-convert
--distance 0` broke jbrd JPEG recovery with a real Lightroom XMP payload AND its
delete gate never tested reconstruction — the original was deleted and the
archive left unrecoverable, the exact v2.0.0 data-loss class the markers were
introduced to prevent. Two claims were investigated and REJECTED (the decoder
preview `shutil.move` targets a temp, not the final TIFF; `_strip_encode_params`
preserves a user caption ending in `gen=N`). All fixes verified against the
pre-fix code and against real photos (`E:\TESTE` copies: the 3-page RGB+IR scan,
Camera-One 16-bit exports) — 1447→1454 tests passing, helper parity green.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 385 | **`--force-convert --distance 0` destroyed the original with a broken reconstruction.** `_copy_metadata` re-serialized XMP INSIDE a jbrd container (breaking `djxl --reconstruct_jpeg` bit-exactness), and the convert delete gate was structural-only — it never ran the reconstruction proof the transcode gate has. Reproduced: jbrd True → reconstructs False → gate deletes anyway | transcoder | ✅ FIXED (`_copy_metadata` now sits inside the same `if not has_jbrd_box(...)` guard as the provenance markers; the full transcode gate — jbrd + `_jxl_reconstructs_to` bit-exact + fail-closed with djxl < 0.12 — ported to the convert gate and to `cmd_auto`. Real-codec proof: Lightroom XMP written by exiftool survives the whole path bit-exact; a deliberately re-serialized jbrd fails `_jxl_reconstructs_to` and the gate refuses) |
| 386 | **A JPEG with a >64 KiB trailer was deleted by the encode gate and then rejected by the decoder itself** — the EOI scan only looked at the last 65536 bytes while the comment named exactly the files that overflow it (Motion Photos, appended thumbnails) | transcoder | ✅ FIXED (the JPEG branch walks BACKWARD from EOF in 1 MiB chunks until it finds EOI — trailer-after-EOI is legitimate, no EOI anywhere is not. Tested: truncated → refused, 3 MB without EOI → refused, EOI straddling the chunk boundary → accepted, 200 KB trailer → full round trip bit-exact) |
| 387 | **The smart-sync skip never checked the `jxlphoto-src` marker** — a master TIFF (no marker) with mtime ≥ its JXL was "up to date", admitted to `--delete-skipped`, and the JXL — which is NOT its decode — was deleted on the strength of an unrelated file | decoder | ✅ FIXED (the skip branch runs `_decode_output_is_ours`; no marker ⇒ status `refused`, never `skipped` — plus a belt in the delete gate itself: a `skipped` source whose TIFF carries no marker is kept fail-closed. Real-codec proof: the master TIFF is refused in dry-run preview AND in the real run, JXL survives) |
| 388 | **Multi-page marker reads were fail-open** — timeout, rc≠0 and exceptions all degraded the batch to standalone pages; every page decoded to a valid own TIFF and the gate deleted the group, losing SubfileType (the IR page became a common page), inherited ICC, grayscale/depth. The recompressor's twin was closed fail-closed in #363; the decoder stayed open | decoder | ✅ FIXED (a run-level `_mpg_marker_failures` set marks every unread batch — rc≠0 counts even when exiftool emits no JSON `Error` key — and the gate keeps ALL JXLs of affected groups with a warning; the dry-run preview mirrors it. Real-codec proof: with a failing exiftool, `kept by a gate: 1`, nothing deleted; with a real exiftool the RGB+IR group merges and `--delete-skipped` deletes legitimately) |
| 389 | **TIFF MINISWHITE was archived tonally inverted, silently** — photometric 0 missed the rejection list while its siblings (SEPARATED, PALETTE, Lab, YCbCr) were all refused; `page.asarray()` returns raw samples (0=white) and the JXL came out MINISBLACK | encoder | ✅ FIXED (MINISWHITE rejected like the others via `_log_rejected_file`; inversion in the reader was rejected as the riskier fix. Real-codec proof: a real photometric-0 TIFF is refused with a clear reason; MINISBLACK control still encodes) |
| 390 | **`cmd_auto` PNG-only + `--distance 0` deleted with no confirmation at all** — `has_lossy` and `has_lossless` were both False, so no `confirm_deletion_*` ran | transcoder | ✅ FIXED (d=0 counts as lossless like `cmd_convert` already did: PNG-only d=0 asks `confirm_deletion_jpeg`. Real-codec proof: the run cancels at the prompt instead of deleting silently) |
| 391 | **`--delete-skipped` + action `copy` skipped the MD5 proof** — for a pre-existing output (`processed_this_run=False`) the source was deleted on the integrity check alone, though proving the copy byte-exact is trivial exactly there | recompressor | ✅ FIXED (the copy gate fires on the action regardless of who produced the output; no proof ⇒ keep, fail-closed) |
| 392 | **A `Software` read failure left the OLD lineage chain migrate into the JXL** — rc≠0 → `original_sw = ""` → no `-Software=` cleanup → `-tagsfromfile` copied the stale chain beside the fresh Description; the recompressor later merged the two contradictory records and inflated `gen` | encoder | ✅ FIXED (a failed read raises and the file errors out — fail-closed like the rest of the lineage path. The "empty stdout with rc=0" case is deliberately NOT a failure: that is a normal new TIFF with no Software tag) |
| 393 | **A bare-codestream source + `d=0` errored per file, guaranteed** — `--container=1` was conditional on distance, the naked output made the restamp's exiftool refuse every file | recompressor | ✅ FIXED (`--container=1` unconditional. Real-codec proof: a real `ff0a` codestream recompresses to a container, restamps, verifies — 0 errors. The keep-smaller copy of a bare SOURCE still refuses at the delete gate, which is the documented rule, not a regression) |
| 394 | **The preflight did not know `exiftool(-k).exe`** — `shutil.which("exiftool")` only, while `_get_exiftool_cmd()` accepts the stock Windows download names; the script exited "Missing required tool(s)" with the tool on PATH | recompressor | ✅ FIXED (the preflight resolves through `_get_exiftool_cmd()`, same as the other three scripts) |
| 395 | **The mode menu lied about JXL→JXL in-place** — mode 0 said "side by side in same folder" and mode 8 "originals kept" while the recompressor REPLACES the source; the correct text existed only in the `[?]` screen, after the decision point | wrapper | ✅ FIXED (modes 0/8 say the source is replaced when the conversion is JXL→JXL, in both the wizard and the manual list; the stale "nothing destroys anything" comment rewritten) |
| 396 | **The manifest continued after `rc == -1`** — a child killed by the idle-timeout or a failed launch was just "failed", and every following entry relaunched into the same fault mid-delete/mid-encode | wrapper | ✅ FIXED (`rc == -1` aborts the rest of the manifest via the same fatal path as exit 2, with its own `killed` state and a message that does NOT promise "nothing was deleted" — the child may have died mid-delete) |
| 397 | **Manifest CSV relative paths resolved against the wrapper's CWD** — under Task Scheduler that is `C:\Windows\System32`; the run scanned/deleted there or found nothing and reported `ok=0, exit 0` | wrapper | ✅ FIXED (source/dest are anchored on the CSV's folder in the loader, `..` still refused, and the error message no longer suggests relative paths are fine) |
| 398 | **The cross-entry collision guard never compared A's output with B's Source** — output×output and Source×Source were walked, but an entry whose Source IS another entry's (still nonexistent) output folder recompressed freshly-created files, losing a generation | wrapper | ✅ FIXED (`_manifest_output_source_collisions` runs the same walk with the output-tree resolver and refuses/warns like the other guards; the canonical case from the report is flagged) |
| 399 | **The distance dead zone was not applied in `_classify`** — nominal comparison let `--distance 0.05` "upgrade" a `d=0.02` source that cjxl clamps to a byte-identical output, paying a lossy generation for nothing | recompressor | ✅ FIXED (effective distances: `max(d, _MIN_EFFECTIVE_DISTANCE)` for d>0, d=0 stays 0 — same-distance now falls back to a verbatim copy as the README promises, with a clamp note in the message) |
| 400 | **The mode-4 fallback output folder escaped the own-output skip** — `<nome>_JXL_small` is not one of the four exact names in `_RECOMPRESSOR_OUTPUT_FOLDERS`, so a recursive re-run ate its own output | recompressor | ✅ FIXED (`_is_own_output_path` also recognizes the `_jxl_small` suffix, below the input root only; the wrapper mirror got the same shape locally so it stays closed even if the child regresses) |
| 401 | **A nonexistent input exited 0** — `is_file()` false → treated as a folder → rglob over nothing → warning + success, so a typo in an unattended preset read as a clean run | recompressor | ✅ FIXED (`parser.error("input path does not exist...")`, same contract as the decoder and encoder) |
| 402 | **`_merge_lineage_blocks` read only the first `gen=`** — the round-38 fix (#373) reached `_reconcile_gen` but not the merge used by the reader and the restamp; a restamp rebuilt the chain with `gen=1` and the append rewrote `gen=5` out of the file — loss in the downward direction | recompressor, encoder | ✅ FIXED (`max()` over all tokens per field in BOTH copies, AST-identical — parity test green; verified by execution: `'gen=1 | ... | gen=5 | ...'` now merges to stored=5, matching `_reconcile_gen`) |
| 403 | **A mode-99 manifest repeat discarded `last_mode_config` instead of validating it** — a preset saved with a custom export marker silently ran with the current global marker | wrapper | ✅ FIXED (mode 99 preserves `export_marker`/`export_subfolder`; the stale "always empty on a mode-99 run" comment removed) |
| 404 | **A single-FILE run warned "Output outside input tree" per file in modes 4/5** — the encoder and recompressor had the anchor fix, the transcoder inferred `single_file` from `input_root.is_file()` which never fired (the cmds pass the file's PARENT), and `resolve_output_convert` never got any fix | transcoder | ✅ FIXED (explicit `single_file` flag on both resolvers — recompressor pattern — because the callers disagree on what root means: cmd_transcode/cmd_convert pass the parent, cmd_auto passes the file. Proven against the pre-fix code and via the real CLI on both paths; folder runs still warn) |
| 405 | **The provenance-marker write ignored exiftool's rc** — a failed marker write still returned `copied=True` at debug level, so the TIFF read as an original master next run and the decoder refused to re-sync it | decoder | ✅ FIXED (rc checked: a failed write is a warning and `copied=False`; the except path degrades the same way) |
| 406 | **A metadata-failed output was promoted to the final path BEFORE the `meta_ok` verdict** — the gate held the JXL that run, but the fresh-mtime TIFF made the next run classify `SKIP (sync)` and `--delete-skipped` deleted the JXL, the only copy of those metadata | decoder | ✅ FIXED (the verdict runs before promotion: a failed-metadata output is discarded, the previous final keeps its old mtime, the JXL is retained) |
| 407 | **`checksums.md5` reads were unguarded** — no `try`, no `utf-8-sig` (a Notepad BOM mismatched the first token forever), and the `md5_of_file` in `_jxl_binds_to_archived_jpeg` sat OUTSIDE the function's try: one locked or non-UTF8 file killed the whole run without a summary | transcoder | ✅ FIXED (both readers: try/except + `utf-8-sig`, failure reads as None — fail-closed KEEP; the stray `md5_of_file` moved inside the try, the spot rounds 37/38 missed) |
| 408 | **`--rename-from/--rename-to` were silently ignored on transcode paths** — the convert applied them, the transcode accepted-and-dropped them, and the docs listed them unscoped | transcoder | ✅ FIXED (explicit warning on both transcode call sites, scoped per group in `cmd_auto`; the README now says the flags are convert-only) |
| 409 | **The "dry-run lies" family, round-38 leftovers** — the recompressor counted would-be-skipped outputs as deletions (`_would_skip` had one call site), the transcoder's convert/auto reported `errors=0` under provenance refusals, the decoder's preview ignored `_would_refuse`/`--matrix` and counted an incomplete group as 1 kept, the encoder's `ok=len(all_items)` ignored smart-sync skips | all four scripts | ✅ FIXED (each topline now models what the real run does: recompressor excludes `_would_skip` unless `--delete-skipped` widens the gate; transcoder convert/auto carry `errors=len(_refused)`; decoder preview excludes refusals/matrix and counts real kept JXLs, batch-reading markers; encoder counts sync skips via the same condition `convert_one` uses) |
| 410 | **The "temp with its real name in a scanned folder" family** — beside-final temps `<32hex>_<final>.<ext>` that an external kill orphaned were adoptable as real inputs next run; no sweep covered them (only `TEMP2_DIR`), and the recompressor's own docstring admitted it | all four scripts | ✅ FIXED (every beside-final/in-place temp wears a non-final `.tmp` suffix — `os.replace` does not care, readers are content-driven; the recompressor's REPLACE-FAILED paths clean the temp up; `cmd_auto`'s encode temp goes through the same rule) |
| 411 | **`--repair-jbrd --dry-run` wrote beside the source** — the proof copy was written BEFORE the dry-run branch, so a read-only archive marked every file STILL BROKEN despite "nothing is written" | transcoder | ✅ FIXED (the dry run writes its copy to `TEMP_DIR`, like the reconstruction temp) |
| 412 | **`_auto_repair_copy` ignored `TEMP_DIR` and named its temp `.jxl`** — the v2.1.1 changelog claimed both were fixed, but only `_repair_one_jbrd` was | transcoder | ✅ FIXED (`dir=TEMP_DIR` with system-temp fallback, `.tmp` name) |
| 413 | **`--provenance` was silently inert without `--delete-source`** — assigned, read only inside the delete branch, no warning (unlike `--delete-skipped`, which has one) | recompressor | ✅ FIXED (explicit warning at startup, mirroring the `--delete-skipped` one) |
| 414 | **The repeat/preset panel showed `Quality` for presets that never receive it and omitted `Distance` for JXL→JXL** — the dead knob advertised, the live one hidden, right before "Proceed?" | wrapper | ✅ FIXED (the panel reuses `_describe_session`'s direction filter: Distance for JXL→JXL, Quality only where it is sent) |
| 415 | **`save_config()` was non-atomic and `--list-presets` rewrote the documented read-only config** — two instances or a mid-dump crash corrupted config+presets; the loader then dropped everything to defaults with one warning. The children got temp+replace+lock in v2.1.1; the wrapper did not | wrapper | ✅ FIXED (`save_config` writes to a temp and `os.replace`s it; `check_dependencies` takes a `persist` flag and `--list-presets` runs with `persist=False` — verified byte-identical after a real run) |
| 416 | **`repair_jbrd_flow` did not strip quotes from the typed path** — Explorer's "Copy as path" (which quotes) gave "Folder not found" for a folder that exists, while every other wizard prompt strips | wrapper | ✅ FIXED (both prompts pass through `_strip_surrounding_quotes`) |
| 417 | **The mode-99 fix left stale comments and an incomplete panel** — covered by #395, #403, #414 above | wrapper | ✅ FIXED (see those entries) |
| 418 | **Doc↔code divergences (all confirmed):** `gen≥1` vs `gen >= 2`; positional output "modes 0, 2, 5" vs 0-and-2; a `--jpeg_quality` forwarding claim in the jbrd path that does not exist; decoder positional "mode 0 only" vs 0-and-2; `DELETE_CONFIRM` described as mode-8-only; log names without the `_<pid>` suffix | docs | ✅ FIXED (all four script READMEs + the tools README corrected; `tests/test_docs_cover_the_flags.py` green. The round-38 #372 gen≥2 text was re-checked and stands) |

Regression tests: `tests/test_audit_round39_decoder.py` (21), 
`tests/test_audit_round39_transcoder.py` (30), `tests/test_audit_round39_item29.py`
(7) — every behavioral fix proven against the pre-fix code (extracted with
`git show HEAD:<script>` / file snapshots, never `git stash`), plus real-codec
verification for items 1, 2, 3, 4, 5, 6, 9 and 22 against actual photos
(Lightroom-style XMP via exiftool, a 200 KB-trailer JPEG, the E:\TESTE 3-page
RGB+IR scan with a simulated exiftool failure, a real MINISWHITE TIFF, a real
bare codestream). The reviewer's post-fix re-verification (by reading and by
execution) confirmed all 34 closed; its one new finding — the decoder's
`_would_skip_group` dry-run mirror missing the #387 fix — was closed the same
day with a pre-fix proof, and item 29's half-fix (the `is_file()` inference
that never fired) was replaced by the explicit `single_file` flag.

---

## Round-38 audit (2026-09-21)

Third audit of v2.1.0, from `bug_report_260921.md` — 28 findings across all
four scripts plus the wrapper, several reproduced by execution against the
real fixtures. Headline: the encoder archived TIFF Lab/YCbCr as silently
inverted RGB, and the decoder's `--matrix --delete-source` discarded the alpha
channel and then deleted the source. All fixes ship in v2.2.0 (the v2.1.1 beta line).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 357 | **TIFF Lab/YCbCr was archived as silently inverted RGB** — tifffile returns raw samples; the encoder fed them to cjxl as if they were RGB | encoder | ✅ FIXED (the photometric gate rejects CIELAB/ICCLAB/ITULAB, SEPARATED, PALETTE and YCBCR with a per-file reason, same fail-closed shape as every other unsupported photometric) |
| 358 | **`--matrix --delete-source` discarded the alpha and deleted the source** — the matrix pipeline decodes through PPM, which has no alpha channel, yet the delete gate certified the output | decoder | ✅ FIXED (matrix mode cannot prove alpha reached the TIFF, so `--delete-source` under `--matrix` ALWAYS keeps the sources — fail-closed, with the remedy named: use roundtrip/basic for deletable decodes. Verified against a real RGBA encode: dry run says "would DELETE NO source", real run keeps the JXL; documented in the decoder README) |
| 359 | **A source named `*_page<N>.tif` came back with the wrong name** — the split-name heuristic treated the source itself as a page of a split | decoder | ✅ FIXED (page detection distinguishes real split members from a source that merely carries the suffix; the decode writes the source's own stem) |
| 360 | **`--provenance path\|content` was inert in the recompressor** — accepted, never consulted | recompressor | ✅ FIXED (wired into the delete path; without `--delete-source` it now warns explicitly instead of silently doing nothing) |
| 361 | **A grayscale page with its own RGB ICC failed every encode** — cjxl refuses an RGB profile on grayscale samples | encoder | ✅ FIXED (the page's ICC is checked against its channel count and dropped/handled before cjxl runs, with a log) |
| 362 | **`--none`: an EXIF copy failure was ignored and the gate deleted the source** | decoder | ✅ FIXED (the none-mode metadata copy checks its result; a failed copy is an error and retains the JXL) |
| 363 | **A multi-page marker read failure zeroed the group veto** — unreadable markers degraded the group to standalone pages, each deletable on its own | recompressor | ✅ FIXED (`mpg_complete=False` on any marker-read failure: nothing in the affected run is deleted — the same recipe the decoder adopted in #399) |
| 364 | **A JXL→JXL manifest preset hit the HHMM gate in unattended runs** | wrapper | ✅ FIXED (unattended manifest runs carry the confirmation state instead of falling into the interactive gate) |
| 365 | **A single output derived from page > 0 lost its markers** | encoder | ✅ FIXED (the encode record carries the provenance markers regardless of which page seeded the output) |
| 366 | **`--export-marker ""` raised IndexError** | recompressor | ✅ FIXED (empty marker is guarded — `if not marker_lower` short-circuits the match logic) |
| 367 | **`--workers 0` raised a traceback** | recompressor | ✅ FIXED (validated with `args.workers < 1` at argument time) |
| 368 | **`--jbrd-policy convert` had no per-file log** (the README promises one) | recompressor | ✅ FIXED (the convert decision logs per file) |
| 369 | **The dry run counted refused sources as converted/deleted** | recompressor | ✅ FIXED (refusals are excluded from the simulated toplines) |
| 370 | **The deletion count never reached the wrapper's red panel** (it fell into the dim generic line) | wrapper | ✅ FIXED (the recap carries the deletion count into the panel) |
| 371 | **False "Output outside input tree" in modes 4/5 with a single-FILE input** — the resolver anchored on the file itself | recompressor, encoder | ✅ FIXED (`anchor = input_root.parent if single_file` / `input_root.parent.parent` when the resolver receives the file — the transcoder got the same shape only in round 39, see #404) |
| 372 | **The `--on-regeneration` help said `gen>=1`** (the code uses 2, deliberately — encoder outputs are born at gen=1) | recompressor | ✅ FIXED (docs corrected to gen ≥ 2; re-checked in round 39's docs sweep) |
| 373 | **`_reconcile_gen` read only the first `gen=` token** — a chain with multiple gen entries sub-counted generations downward, the direction `--on-regeneration` does not forgive | recompressor | ✅ FIXED (`findall + max` over every token; the round-39 sweep extended the same fix to `_merge_lineage_blocks` in both copies, see #402) |
| 374 | **Manifest mode 0 with a file Source and Destination pointing at the file became an output positional** | wrapper | ✅ FIXED (the manifest builder no longer turns that pair into a positional) |
| 375 | **`_manifest_output_collisions` ignored rows with a file Source** | wrapper | ✅ FIXED (file Sources take part in the collision walk) |
| 376 | **Auto mode picked the wrong sibling folder for JXL→JXL in modes 4/5, and a JPEG→JXL lossless preset carried `q=`** | wrapper | ✅ FIXED (both builder bugs corrected) |
| 377 | **`native.icc` was reused across group pages** — page 2 inherited page 1's profile | decoder | ✅ FIXED (the native profile is resolved per page) |
| 378 | **The `--delete-source` dry run counted groups that would be refused; ignored thumbnails stayed out of the kept count** | decoder | ✅ FIXED (the preview excludes would-be refusals and counts kept JXLs; round 39's #409 completed the mirror) |
| 379 | **`--repair-jbrd` had no per-file try/except and no `--summary-json`** | transcoder | ✅ FIXED (per-file exception handling and a summary payload) |
| 380 | **`md5_of_file` unprotected in the delete gate — one locked file killed the whole run** | transcoder | ✅ FIXED (partially here, the last spot in `_jxl_binds_to_archived_jpeg` moved inside the try in round 39's #407) |
| 381 | **The transcode dry run reported `errors=0` for provenance refusals** (the `_delete_extras` variant without `--delete-source`) | transcoder | ✅ FIXED (`errors=len(refused)` in cmd_transcode; the convert/auto variants were still zero — completed by round 39's #410) |
| 382 | **`--to-srgb`/`--icc-profile` silently ignored when routing fell to transcode** | transcoder | ✅ FIXED (warned explicitly — transcode is bit-exact by definition, there is nothing to apply) |
| 383 | **`--force-transcode` on PNG only errored inside the worker** (late, cryptic) | transcoder | ✅ FIXED (the error surfaces at plan time) |
| 384 | **`%TEMP%\jxl_photo_sRGB.icc` was written non-atomically and unvalidated** | transcoder | ✅ FIXED (cache + lock + atomic write with validation) |

Regression tests: `tests/test_audit_round38.py` and the per-script suites
touched at the time. Spot-reverified during the round-39 session by code
inspection (#357, #359, #366, #367, #384) and by the consolidated audit's own
cross-references (#363, #371, #373).

---

## Round-37 audit (2026-09-20)

The second audit of v2.1.0, from `bugs_to_fix_260920.md`. Ten bugs, all in the
safety/reporting layer around the codecs — the conversion core is again
untouched. Headline: a dry run could promise outputs the real run refuses, and
every script wrote its output under the FINAL name, so a run killed externally
left a truncated file with a fresh mtime that the next smart-sync run trusted
forever. All fixes ship in v2.1.1.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 347 | **The wrapper dropped the recompressor policies.** Step 6A rebuilt `advanced_options` from scratch, discarding the `on_downgrade`/`on_regeneration`/`on_unknown`/`jbrd_policy`/`no_keep_smaller` already chosen in Step 6 — the child fell back to `ask`, a SILENT SKIP on the wrapper's pipe. The manifest builder never emitted `--on-unknown`/`--jbrd-policy` at all, and the recompressor wizard branch never asked them | wrapper | ✅ FIXED (`_carry_recompress_policies()` carries the five keys through every branch of Step 6A, including the advanced-declined path; the recompressor branch asks `on_unknown` (default convert) and `jbrd_policy` (default copy) in rich and plain modes and no longer asks the transcoder's no-md5/no-verify/output-suffix; both builders emit `--on-unknown` and `--jbrd-policy`) |
| 348 | **`--encode-tag xmp` ignored a lineage chain sitting in EXIF Software.** A TIFF recovered by the decoder from a `--encode-tag software` JXL carries the `gen=/cjxl d= e=` chain in EXIF Software; `-tagsfromfile -exif:all` copied it into the new JXL next to the fresh dc:Description record, and the recompressor — which merges both fields — trusted the STALE one (wrong d/e, inflated gen) | encoder | ✅ FIXED (the xmp branch mirrors the software branch in reverse: `_merge_lineage_blocks` over both fields seeds the dc:Description record, then the machine block is stripped from Software — unrelated user text, e.g. an editor name, is kept. Real-codec regression test: Software chain → merged Description, clean Software) |
| 349 | **The keep-smaller fallback skipped the copy MD5 proof.** `_delete_gate` gated the byte-for-byte check on `action == "copy"`, but the KEEP_SMALLER fallback reports status `"copied"` with action still `"convert"` — a CORRUPT copy certified the deletion of its source | recompressor | ✅ FIXED (the gate fires on `action == "copy" or status == "copied"` — a verbatim copy is the strongest proof there is, so it is required, not optional) |
| 350 | **Outputs were written under their FINAL name.** A run killed externally (idle-timeout kill, Ctrl+C, power loss) left a TRUNCATED file at the final path with a NEW mtime, which the next smart-sync run then treated as up to date forever | all four scripts | ✅ FIXED (uuid temp BESIDE the final, promoted with an atomic same-folder `os.replace` only after the integrity check — the final name only ever names a verified, complete file. Encoder/decoder/transcoder redirect inside the workers when `write_path == final_path`; the recompressor assigns the temp in `main()` and promotes in a new `process_group` branch — `_promote_from_staging`'s `shutil.move`/`os.rename` refuse an existing destination on Windows, so a keep-smaller re-run over an existing output needs `os.replace`) |
| 351 | **`checksums.md5` appends raced between child processes.** `_md5_db_lock` is a thread lock — per process. Two manifest entries targeting the same folder are two child processes, and their appends interleaved mid-line, corrupting the db | transcoder | ✅ FIXED (`_append_checksum_line`: a sibling `<db>.lock` created O_EXCL with backoff, 10 s timeout, 120 s stale reclaim, fail-CLOSED on every path — a lock that cannot be taken means the line is NOT written, since a missing entry reads as "no provenance recorded" and blocks deletions, while a torn line is worse) |
| 352 | **Dry runs skipped the provenance refusal gate** — the simulation promised outputs the real run refuses, and the summary reported errors=0 for a run that will fail. The recompressor dry run also exited nonzero | decoder, recompressor | ✅ FIXED (the gate runs in dry runs as a PREVIEW: `DRY \| would REFUSE` per file, counted in the summary's errors, no item leaves the plan; the recompressor dry run exits 0 — a simulation with predicted failures is still a successful simulation, same contract as the encoder's) |
| 353 | **Two runs started in the same second opened the SAME log file** — timestamp-only names, so two manifest children appended interleaved into one log | all four scripts + wrapper | ✅ FIXED (`{timestamp}_{pid}.log`, with a counter bump for same-process repeats inside one second) |
| 354 | **A missing final output left the decoder's delete gate silently** — `continue` with no `kept++` and no KEEP line, invisible in the summary | decoder | ✅ FIXED (`_delete_stats["kept"] += 1` + a `KEEP (final output missing)` warning) |
| 355 | **The jbrd repair wrote its working copy as `*.jxl`** — a crash between the strip and the cleanup left a fake input the next recursive scan would eat — and `_jxl_binds_to_archived_jpeg`'s reconstruction `mkstemp` ignored `TEMP_DIR` | transcoder | ✅ FIXED (`<uuid>_repair_<stem>.tmp`; `mkstemp(dir=TEMP_DIR)`) |
| 356 | **(a) The wrapper's mode-6 collision mirror exempted the requested subfolder** the real finder does NOT exempt (mode 6 has no requested subfolder — the exemption is mode-7 semantics), reporting collisions the child would never produce; **(b) `--repair-jbrd` demanded cjxl** it never invokes — repair only decodes (djxl ≥ 0.12) and edits metadata (exiftool) | wrapper, transcoder | ✅ FIXED ((a) the mirror passes `honor_requested_subfolder=(mode != 6)`, matching the finder exactly; (b) repair is routed before the full tool check with its own two-tool requirement) |

Regression tests: `tests/test_audit_round37.py` (23 tests; the #348 lineage
test is real-codec, skipped without cjxl/djxl/exiftool). Proven against the
pre-fix code (`git show HEAD:<script>` copies): 20 of 23 fail. The three that
pass are the #349 positive control (a faithful copy must still delete), the
#350 recompressor promotion pin (pre-fix `shutil.move` also landed the bytes,
just non-atomically), and the #351 concurrency test (torn appends are
timing-dependent — the fail-closed lock test is the discriminator).

---

## Round-36 audit (2026-09-19)

A review of the round-35 fixes against the real fixtures (`E:\TESTE`: Capture One
exports and the RGB+IR film scans). The round-35 suite passed in full; five of its
fixes had nevertheless opened new holes, two of them data-losing, and every one
invisible to the mocked tests. `tests/test_audit_round36.py` adds real-codec tests
(cjxl/djxl/exiftool, skipped when absent) for exactly that reason.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 339 | **Refusing a master TIFF reported a SKIP — and `--delete-skipped` then deleted the JXL.** #326 returned `"skipped"` for the refusal. A skip admits the source to `--delete-skipped`, so with `--delete-source --delete-skipped` the JXL was deleted on the strength of a TIFF that is NOT its decode (it is older than the JXL and never went through this tool). Reproduced: `photoA.jxl` next to a `photoA.tif` holding a different photo — the log printed `KEEP (refusing to overwrite ...)` and the very next line `DELETED source (already archived)`. The dry-run preview (`_would_skip_group`) predicted the same deletion | decoder | ✅ FIXED (own status `"refused"`: never a skip, never deletable, silent in the staging mover, counted apart — a WARNING block lists the refused TIFFs at the end and the summary carries `Refused (existing TIFF is an original master)`; the exit code is unchanged, since refusing is the intended safe outcome and a folder where the encoder left TIFF + JXL side by side would otherwise fail every scheduled sync. `_would_skip_group` returns False for it, and the dry run now previews the refusals) |
| 340 | **The lineage merge collapsed real generations.** #328's `_merge_lineage_blocks` deduplicated entries with a set, also INSIDE one field — but `cjxl d=0.1 e=7 \| cjxl d=0.1 e=7` (decode, then re-encode at the same settings) is two generations, the very case the append-only chain exists to record. A legacy two-generation file read as gen=1, so the gen≥2 regeneration guard stayed silent; a restamp deleted one history entry and wrote gen=2 instead of 3 | encoder, recompressor | ✅ FIXED (no dedup inside a field. Across the two fields: a mirror, or one chain being a prefix of the other, is ONE history (the longer one); anything else is split history and both are kept, dc:Description first — the older side in every shape this toolkit produces. Parity-pinned copies stay identical) |
| 341 | **The multi-page veto never saw the page that failed.** #331 built the groups only from pages that were deletable this run; a page whose conversion FAILED (or was policy-skipped, or refused by provenance) was left out, the group looked one page long, and page 0 was deleted alone — reproduced with the film scan's IR page failing. Also: the group key was the id alone, so a copy of the same split in another folder could veto (or be vetoed by) this one | recompressor | ✅ FIXED (every planned page is recorded — not-settled ones as silent blockers that are never deleted nor counted as KEEP; `main()` passes all items, provenance refusals included; groups are keyed by (folder, id), like the decoder's) |
| 342 | **Every mode-0 manifest row of JXL→JXL exited 2.** #332 refused an output equal to the input in mode 0 too — but mode 0 is flat, so that is exactly an in-place run, and a manifest row always sends it (the loader fills an empty Destination with the Source). The wrapper's in-place gate from #329 only matched an EMPTY Destination, which a manifest never has, so mode-8 rows fell into the child's hidden HHMM prompt again (headless: exit 3) | recompressor, wrapper | ✅ FIXED (the refusal applies to mode 2 only; the wrapper's new `_recompress_entry_in_place()` treats mode 8, and mode 0 with no Destination or Destination == Source, as in place — both for the HHMM gate and for `--delete-confirm-off`) |
| 343 | **In-place detection compared unnormalized paths.** A relative input with an absolute output of the same folder (or the reverse) was not recognized as in place, so `cjxl` was pointed at its own input file as the output instead of taking the temp-file + atomic replace path | recompressor | ✅ FIXED (`abspath` + `normcase` on both sides) |
| 344 | **`--repair-jbrd` could claim a repair it never made.** #323's strip ignored exiftool's exit code: on a JXL exiftool refuses to edit (a `[minor]` Exif oddity) it logged "markers stripped, reconstruction still fails" although nothing was stripped. The edit ran on the archive itself and stayed there when the reconstruction still failed. After a real repair `checksums.md5` still held the ORIGINAL JPEG's md5 and the old self-hash, so every later lossless decode failed MD5 verification and the delete gates refused the file forever | transcoder | ✅ FIXED (the repair works on a copy next to the file and replaces it only when the copy provably reconstructs — a failure leaves the archive byte-for-byte untouched; the exit code is checked, retried with `-m`, and the markers are re-read to confirm they are gone; after a repair the db gets the reconstructed JPEG's md5 and the new self-hash; a dry run performs the same test on the copy, so WOULD REPAIR is a tested prediction) |
| 345 | **Recompressed metadata stayed Brotli-compressed.** #333 reordered the boxes, but cjxl ≥ 0.12 carries the source's Exif/XMP across as `brob` boxes and exiftool edits them in that form — IrfanView cannot read `brob` (README, *Viewer quirks*), so the EXIF stayed invisible | recompressor | ✅ FIXED (the restamp runs with `-api Compress=0`: plain `Exif`/`xml ` boxes, before the codestream, exactly like the encoder's outputs) |
| 346 | **The round-35 entries were filed as #172–#187** at the end of this document, reusing numbers that already belong to v1.8.1 bugs (the table rows 172–187 below) and breaking the cross-references this file relies on | docs | ✅ FIXED (re-filed as #323–#338 in a Round-35 section at the top, in the file's table format) |

---

## Round-35 audit (2026-09-18)

The first audit of v2.1.0, run against the real fixtures. Headline: since
v2.0.0 the JPEG → JXL transcode was no longer bit-exact recoverable for any JPEG
that already carried XMP, and `--delete-source` deleted those JPEGs anyway.
Several of these fixes were reworked in round 36 (noted per row).

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 323 | **CRITICAL — XMP markers in jbrd containers broke bit-exact JPEG recovery.** Since v2.0.0 (#268) the `jxlphoto-src:`/`jxlphoto-srcsum:` markers were written into every JXL, jbrd containers included. For a source JPEG that already had XMP (Lightroom / Capture One exports) the appended XMP makes `djxl --reconstruct_jpeg` fail, while the delete gate (MD5 recorded + jbrd present + integrity) still certified the output — `--delete-source` destroyed originals that could no longer be recovered. The same JPEG through v1.9.1 reconstructs with an identical MD5 | transcoder | ✅ FIXED (no marker is ever written into a jbrd container — provenance there is `checksums.md5` plus the content-binding check; the encode-direction delete gate runs a REAL `--reconstruct_jpeg` and compares bytes before unlinking a JPEG, failing closed with djxl < 0.12; new `--repair-jbrd` audit/repair mode — reworked in #344) |
| 324 | **CRITICAL — `--delete-skipped` alone deleted sources** with no confirmation and no provenance check: in mode 2 a same-named output from a DIFFERENT photo was enough to destroy the only copy of a source, exit 0 | recompressor | ✅ FIXED (inert without `--delete-source`, with a warning, like the other three scripts) |
| 325 | **CRITICAL — failed recompressions left their output behind**: at the FINAL path (smart sync then skipped the file forever), or as `<uuid>_name.jxl` next to the source in place (picked up as a new input next run) | recompressor | ✅ FIXED (the encoder's `output_dirty`/identity-checked cleanup, ported) |
| 326 | **CRITICAL — the decoder overwrote the original TIFF master** in the default smart sync when the encoder's mode 0 had left `foto.tif` + `foto.jxl` side by side: "JXL newer" → OVERWRITE with the lossy decode, no delete flag involved | decoder | ✅ FIXED (an existing TIFF without the decoder's own `jxlphoto-src` marker is refused; `--overwrite` is the explicit override; TIFFs written in `--none` mode carry no XMP, so they need `--overwrite` to be re-decoded — the safe direction — reworked in #339) |
| 327 | **HIGH — the regeneration guard fired on the main use case**: encoder outputs are born at gen=1, so `gen >= 1` turned every first recompression into `ask` — headless runs skipped everything, the wrapper's `copy` default copied without compressing | recompressor, wrapper | ✅ FIXED (threshold `gen >= 2`; wrapper default `convert`; README table corrected) |
| 328 | **HIGH — lineage lost when the record changed fields**: the restamp stripped the other field's chain instead of merging it (gen=1 written where gen=2 was true); the encoder's software mode left a stale chain in dc:Description and seeded a bare `cjxl` segment | encoder, recompressor | ✅ FIXED (parity-pinned `_merge_lineage_blocks()`; reading reconciles gen over both fields — reworked in #340) |
| 329 | **HIGH — wrapper out of step with the recompressor**: wrong folder names (`converted_jxl` for `recompressed_jxl`/`JXL_recompressed`) in previews and in the delete panel; modes 0/8 described as "side by side" where the recompressor REPLACES; in-place recompression not gated as destructive (no HHMM, `--run-preset` let it through, the child's prompt appeared invisibly mid-stream) | wrapper | ✅ FIXED (real names, REPLACE wording, HHMM gate + `--delete-confirm-off`, preset refusal — manifest detection reworked in #342) |
| 330 | **MEDIUM — cross-volume in-place promotion could destroy the only copy**: the staging move copied ONTO the original non-atomically; on failure the only good copy stayed in staging under a UUID name, swept by `--clean-staging` an hour later | recompressor | ✅ FIXED (temp file in the destination folder, then an atomic `os.replace`) |
| 331 | **MEDIUM — multi-page groups could be deleted page by page**, spreading a document across two folders | recompressor | ✅ FIXED (all-or-nothing per `jxlphoto-mpg:` group — reworked in #341) |
| 332 | **MEDIUM — mode 2 with the output equal to the input** replaced root files in place and flattened subfolders into the root, mixed with the originals | recompressor | ✅ FIXED (refused with exit 2 — narrowed to mode 2 in #342) |
| 333 | **MEDIUM — recompressed outputs hid their EXIF from IrfanView**: no `reorder_jxl_boxes` after the restamp | recompressor | ✅ FIXED (reorder after the restamp, before the integrity check — completed by #345) |
| 334 | **MEDIUM — doc examples used modes that ignore the output positional** (mode 5 in the README, mode 3 in the recompressor README) | docs | ✅ FIXED |
| 335 | **LOW — encoder software mode seeded the chain with a bare `cjxl` segment** when the TIFF had no Software tag | encoder | ✅ FIXED |
| 336 | **LOW — a caption containing `cjxl d=1 e=7` counted as a generation** and was duplicated into the chain | encoder, recompressor | ✅ FIXED (chain entries read from whole machine-block segments only) |
| 337 | **LOW — recompressor summary/progress**: aborted counted as errors; failure reasons reached the summary as a bare "error"; the dry run named `--delete-source` when only `--delete-skipped` was armed; `[n/total]` used the raw scan count; an exception outside `convert_one` killed the run | recompressor | ✅ FIXED |
| 338 | **LOW — `_classify` called a gen≥1 chain ending in a `d=0` pass "the FIRST lossy generation"** | recompressor | ✅ FIXED |

---

## Round-34 audit (2026-08-23)

The low-severity sweep over the same tree, grouped per script. None of these
destroys data on its own; each makes the tool lie a little, charge a
confirmation for a run that cannot start, or die with a raw traceback where a
clean error belongs.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 319 | **The wrapper batch.** (a) A JXL→TIFF preset advertised `q=95` — the second direction of #310: `save_last_session` only overwrites `last_quality` when a run supplies one, so the preset carried the quality of whatever JPEG run came before it, a knob the decoder never receives. (b) `execute_workflow` charged the HHMM delete token and pre-created the mode-2 output folder BEFORE noticing the child script is not installed. (c) `--delete-source=1` in expert flags was read as a delete request, but the children declare the flag `store_true` and argparse rejects an explicit argument (exit 2) — a token charged for a run that never starts. (d) `--list-presets`, a read-only listing, was unreachable on a machine with no codecs installed. (e) `_session_number_error` validated only numbers; a hand-edited `provenance` / `multipage_mode` / `compression` / `depth_policy` / `conversion_type` / `icc_profile` / `bit_depth` reached the child's argparse as a command line the user never typed. (f) `_ask_delete_options` wrote its answers straight into the live config, so cancelling the wizard still persisted them via the next unrelated `save_config()`. (g) A hand-written manifest with Mode=7 and a Source ABOVE the marker ran with an empty `--export-subfolder` — mode 6 wearing a mode-7 label, converting every subfolder of the marker. (h) The mode-2 `mkdir` died with a raw traceback on an uncreatable folder. (i) Ctrl+C in a manifest run skipped the end-of-run summary and traceback'd out of `main()`. (j) The manifest-repeat label/disable compared the STRING `"99"` only, so a hand-edited config storing the NUMBER `99` bypassed it | wrapper | ✅ FIXED (each with a regression test in `tests/test_round33_lows.py`. (a) `_describe_session` shows quality only where the child actually receives `--quality`; (b) the script-existence check runs before any gate; (c) a valued delete flag is reported as unrunnable and refused ahead of the token, like #263's ambiguous abbreviations; (d) the listing runs before the cjxl/djxl gate; (e) the enumerated fields are validated against their allowed values — corrupt is REFUSED, not defaulted; (f) the answers are staged on the workflow and persisted only by the save that follows a run; (g) the subfolder is derived from the manifest's Source paths and passed explicitly — entries naming different subfolders need no flag since each Source scopes its own child — and when it cannot be derived, attended runs warn and unattended presets are refused, fail-closed like the overlap guard; (i) the cancelled entry and everything after it are recorded, the summary renders, and `main()` exits 130) |
| 320 | **The encoder batch.** (a) The real-run summary undercounted skipped: mode 6/7 files outside the export marker were counted in the DRY-RUN summary but not the real one. (b) The script-set `TEMP2_DIR` staging path was never validated — only `--staging` was — so an invalid value crashed mid-run with a raw traceback. (c) Zero-page TIFFs: `split` classified a header that opens but yields no pages as corrupt, while `skip`/`ignore` fell through to a per-file ERROR (exit 1). (d) The adopt-scan refusal verified against the CURRENT `--distance` without naming that as the likely cause of a mass refusal. (e) Single-file mode-4/5 runs warned "Output outside input tree" on every legitimate output — the anchor was the file itself. (f) `--thumbnail-suffix` accepted path separators and `..`, writing thumbnails outside the destination. (g) Mode 6's decoder-output skip honored `EXPORT_TIFF_SUBFOLDER` — a mode-7 setting — so a leftover value made mode 6 re-encode decoded TIFFs (generational loss at d>0). (h) Stale-split detection stored the source stem in original case while the compared names were normcased — no match on Windows. (i) `_measure_batch_ratio`'s sort key statted without a guard: one TIFF vanishing between scan and preflight silently killed the whole estimate | encoder | ✅ FIXED (each with a regression test in `tests/test_round34_lows.py`. (c) all multipage modes now classify the zero-page shape as `UnreadableTiff` — corrupt, with the exit code unchanged, per #494's rule that a damaged input is not a failed run; (d) the refusal says the scan ran against this run's distance and to re-run with the archive's; (f) the suffix must be a plain filename suffix; (g) mode 6 has no requested subfolder, so it skips ALL decoder-output folders — the exemption is mode-7 semantics; (i) the vanished file is dropped from the estimate) |
| 321 | **The decoder batch.** (a) `copy_metadata` never checked exiftool's exit code — a failed metadata copy (corrupt tag, write failure) was silently dropped, the TIFF passed the pixel gate anyway, and `--delete-source` removed the JXL holding the only copy of that metadata. (b) A group containing ONLY a thumbnail page kept `strategy="unknown"`, and `"unknown" != 'none'`: under `--none` it got the full XMP/IPTC copy, provenance markers and a JPEG preview that None mode explicitly forbids. (c) A duplicate (page, thumb) entry demoted to standalone kept `is_thumb=True`, so its single-page output TIFF's primary image was tagged `subfiletype=1` (reduced-resolution), which some readers hide. (d) `_counter["done"]` was never reset between runs in the same process, so the second run's progress started at `[N+1/total]`. (e) `process_group`'s `mode` parameter was dead (the delete gate is mode-independent) but every caller still passed it. (f) The script-set `TEMP2_DIR` staging path was never validated — #320b's twin | decoder | ✅ FIXED (each with a regression test in `tests/test_decoder_lows.py`. (a) a copy failure is now a per-file ERROR — the pixels are fine, so the TIFF stays — and the delete gate fails CLOSED on it; (b) a thumb-only group falls back to the first page's strategy, so `--none` keeps its minimal-metadata contract; (e) the parameter is removed, not left to rot) |
| 322 | **The transcoder batch.** (a) #267 was incompletely fixed: the dry-run `--delete-source is ARMED` preview only existed in `_process_file_group` (cmd_auto) — `cmd_transcode` and `cmd_convert` ran the same armed simulation without ever mentioning it, despite the v2.0.1 notes claiming all three. (b) The ICC-conversion paths decoded the intermediate PNG without `--bits_per_sample`, so a 16-bit request relied on `magick -depth 16` upscaling whatever djxl defaulted to instead of decoding at 16-bit. (c) `cmd_auto` charged the strict HHMM lossy token for a PNG→JXL group even at `--distance 0` (lossless modular); `cmd_convert` gates on `distance > 0`. (d) `reorder_jxl_boxes` died with a raw OverflowError when a size-0 box moved off the tail of a ~4 GiB file computed a real size past the 32-bit field. (e) Two silent gate bypasses: the transcode delete gate's missing-final branch `continue`d with no KEEP log or count, and the convert staging mover silently dropped an "ok" result whose staged file was gone | transcoder | ✅ FIXED (each with a regression test in `tests/test_round34_transcoder_lows.py`. (a) the ARMED notice now prints in all three entry points — what #267 always claimed; (b) the intermediate decode passes the requested depth; (c) `cmd_auto` follows `cmd_convert`'s rule; (d) a clear RuntimeError naming the cause; (e) both KEEP, log it, and count it) |

Regression tests: `tests/test_round33_lows.py` (17, wrapper),
`tests/test_round34_lows.py` (13, encoder), `tests/test_decoder_lows.py` (9,
decoder), `tests/test_round34_transcoder_lows.py` (10, transcoder) — 49 total.
The encoder and transcoder files document their pre-fix proof (run the same
file against an extracted HEAD copy of the script); the decoder's
copy_metadata tests fail against the pre-fix code, which returned success on
a nonzero exiftool exit.

---

## Round-33 audit (2026-08-23)

Full-repo audit after round 32, weighted towards the paths that can delete or
overwrite an archive: the decode-side delete gates, the wrapper's manifest
collision model, the staging promotion, and the pre-v2.0.2 group ids. Five
mediums. **The conversion core is again untouched** — every finding sits in
the safety layer around it.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 314 | **The decode-side provenance gates were name-keyed, not content-bound — a swapped same-named JXL could be deleted without ever being archived.** In the JXL→JPEG lossless direction, `checksums.md5` stores the ORIGINAL JPEG's md5 keyed by the JXL's NAME, and both delete gates — the `--delete-skipped` gate in `process_group_transcode` and `_provenance_filter(decode_lossless=True)` — compared that stored hash against the JPEG on disk and never looked at the JXL's own bytes. Replace `photo.jxl` with a DIFFERENT same-named JXL and the old JPEG still matches the stored hash: both gates pass, and `--delete-source` then destroys a JXL that was never archived | transcoder | ✅ FIXED (the gate now binds the JXL's CONTENT, via `_jxl_binds_to_archived_jpeg`. The encoder additionally stores the JXL's own md5 under `<name>.jxl-md5` in `checksums.md5` — a backward-compatible companion line: `read_md5_db` matches names exactly, so the suffixed key can never shadow the plain lookup, and databases written before it existed or read by older versions behave unchanged. When the self-hash is present it is compared directly — an exact identity proof, no decode needed. Legacy databases fall back to `djxl --reconstruct_jpeg` into a temp file (djxl ≥ 0.12), compared against the archived JPEG and the stored hash. A mismatch — or the proof being UNAVAILABLE — returns False: the gate fails CLOSED, the source is KEPT) |
| 315 | **The manifest collision scan never compared its two families against each other (regression from #306).** `_manifest_needs_collision_scan` buckets entries into `marker_dirs` (modes 6/7 whose export marker is an ANCESTOR of the Source — outputs land in a constant subfolder of the marker dir, shared by every entry under it) and `within_source` (everything whose outputs stay inside its own tree), and then only looked for collisions WITHIN each family. A mode-6 entry anchored on `G:\_EXPORT` (outputs in `G:\_EXPORT\16B_JXL`) next to an in-place entry whose Source IS `G:\_EXPORT\16B_JXL` has disjoint Sources in both families — and one shared output folder, written by two child processes that can each only see their own entry | wrapper | ✅ FIXED (a cross-family containment check: because the marker family's output folder sits strictly inside the marker dir, any containment between a `within_source` Source and a marker dir — either way — forces the scan. The function does not know the run's direction, so it cannot cheaply name that subfolder and fails SAFE on anything ambiguous; the cost is a false-positive scan for harmless mixes, which is what #306 was buying back) |
| 316 | **`_read_multipage_markers_batch` matched exiftool's `SourceFile` paths exact-case — the fix #290(a) gave its sibling reader never reached this one.** A differently-cased path (a recased mount point, `8.3` fallout) silently dropped the multipage group markers, so the pages of a split were decoded STANDALONE — and with `--delete-source`, deleted page by page, each one passing every gate because a standalone JXL is the ordinary single-output case | decoder | ✅ FIXED (a normcased index, like `_read_source_markers_batch` and every other path comparison in the provenance layer) |
| 317 | **`_promote_from_staging` deleted the destination after ANY failed move, on the assumption it was partial.** #283's cleanup was right for the case it named (ENOSPC mid-copy) but "the move raised" does not mean "the destination is partial": the move can fail BEFORE touching the destination (a locked or read-only PRE-EXISTING file — a perfectly good archive), and the copy can SUCCEED with only the staging unlink failing (the destination then holds the COMPLETE new output). Both were deleted | encoder, decoder, transcoder | ✅ FIXED (a pre-move identity snapshot — `(mtime_ns, size)` — of the destination. On a failed move the destination is removed only when the move PROVABLY wrote to it AND what it wrote is incomplete; when the state cannot be told apart, the file is kept. The disk-full latch and the staging-kept behaviour are unchanged) |
| 318 | **Re-encoding a lost page of a pre-v2.0.2 archive stamped the NEW group id beside LEGACY-id siblings.** v2.0.2's formula change (#303a) made the id cover the page set, so the re-encoded page landed in a different group than its surviving siblings — the decoder saw two TRUNCATED groups and advised "point the run at the folder holding every page", sending the user hunting for a page that is not missing | encoder + decoder | ✅ FIXED (two parts. The encoder ADOPTS the legacy id when the on-disk siblings prove it — unanimous, matching the legacy formula exactly, and all within the planned page set; a mixed or out-of-set sibling keeps the new formula, since adopting there would invite #303's own shape. Adoption is logged as INFO, and the archive heals into one group. The decoder recognizes the mixed-version shape structurally — several truncated groups in one folder, one source stem, one source checksum, disjoint pages, together exactly the split size every group recorded — and advises a full re-encode (e.g. `--overwrite`) instead of a page hunt; a genuinely truncated group keeps the old advice. The decoder cannot recompute either hash — the source path is not in the markers — which is why the detection is structural) |

Regression tests: `tests/test_jxl_content_binding.py` (9, #314 — swapped
JXL kept on a self-hash mismatch, legacy-db reconstruct fallback matching and
mismatching, djxl<0.12 failing closed, and the suffixed key never shadowing
the plain lookup), `tests/test_audit_round33.py` (6, #315 — cross-family
collisions force the scan, disjoint mixes still skip it), 
`tests/test_multipage_marker_normcase.py` (2, #316), `tests/test_staging_promotion.py`
(3 new, #317 — an untouched pre-existing output and a complete copy with a
failed unlink both survive; a genuinely partial overwrite is still removed),
`tests/test_legacy_group_id_heal.py` (6, #318 — adoption heals the archive
into one group; mixed or out-of-set siblings keep the new formula; the
decoder's mixed-version advice vs a genuinely truncated group).
`tests/test_parity_round29.py` was updated for the `.jxl-md5` companion line.

---

## Round-32 audit (2026-08-19)

Second sweep the same day, aimed at what round 31 did NOT exercise: the decoder's
alternative colour paths (`--matrix`, `--basic`, `--none`, `--target-icc`), the
transcoder's convert direction (PNG output, `--to-srgb`, `--icc-profile`, auto
mode on a mixed folder), encoder modes 1/3/4/5, non-ASCII and bracketed paths,
`--provenance adopt`, and a re-review of everything round 31 had just changed.

**Almost all of it held.** Matrix/basic/none behave as documented (alpha dropped
on the PPM path, 8-bit precision in the LittleCMS transform, no ICC under
`--none`); `--provenance adopt` verified, stamped, and correctly REFUSED an
archive that did not come from its source; the v1.8.2 ignored-thumbnail delete
guard still keeps those sources; a CJK + `[bracket]` + accented path round-tripped
pixel-identical with markers intact; and every `--flag` the wrapper can emit was
checked mechanically against the three child parsers — no orphans.

One real defect, in the one direction round 31 never ran.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 313 | **An RGB ICC was attached to single-channel outputs.** `--to-srgb` and `--icc-profile` hand every decoded image to `magick -profile <sRGB.icc>`, which attaches the profile without converting the image — so a grayscale source came out as a grayscale file carrying an RGB profile. PNG requires the iCCP profile's data colour space to match the colour type, so libpng warns on every read (`iCCP: profile 'icc': 'RGB ': RGB color space not permitted on grayscale PNG`), and a 1-component JPEG with an sRGB profile is wrong the same way. **Reproduced** on a grayscale TIFF and on a film scan's IR page, in both output formats: `b_gray16.png` / `f_scan_page2.png` grayscale with `iCCP data-space='RGB '`, and the matching JPEGs with `ColorComponents=1` + `ColorSpaceData=RGB`. Without the flag the same files correctly carry no profile at all. The encoder learned this first and its README says so — "Inherited RGB ICC is not applied to grayscale pages, which prevents libpng iCCP errors on scanner IR/mask pages" — but the transcoder's convert path never did | transcoder | ✅ FIXED (`_png_is_grayscale` reads the 26-byte IHDR of the decoded intermediate — colour type 0 or 4 — and `_icc_args_for` drops the profile argument for those, keeping it for RGB/RGBA. Decided AFTER the decode, since only the intermediate knows the channel count. Deliberately does NOT widen grey to RGB to make the profile fit: there is no gamut to map, and it would triple every IR page) |

Also noted, not a code defect: `PIP/` holds a fourth copy of all four scripts,
frozen at v1.8.1 and ~2 000 lines behind. It is gitignored, so it cannot drift
into a release by accident, but it was not listed in `AGENTS.md` next to
`claude/` and a repo-wide grep hits it. Added there.

Regression tests: `tests/test_audit_round32.py` (10). Nine fail against the
pre-fix code; the tenth is a control that pins the shape of the defect (an RGB
profile inside a colour-type-0 PNG) and passes on both sides.

---

## Round-31 audit (2026-08-19)

Full-repo audit of HEAD after round 30: all four scripts read end to end, then
exercised against the real fixtures and a 12-file matrix of synthetic TIFFs
built to cover the shapes the mocked suite cannot (RGB 16/8, grayscale, RGBA,
gray+alpha, a 3-page scan with an IR `MASK` page, a thumbnail at page 0, sources
named `*_page3` / `*_thumbnail`, mixed per-page depths).

**Single-file conversion came out clean again**: every lossless round trip was
pixel-identical with ICC, photometric and `SubfileType` preserved, JPEG↔JXL
recovered byte-identical, and each delete gate refused when it should
(cross-run provenance, incomplete split, discarded pages, un-promoted staging,
an impostor archive caught by `--verify-roundtrip`).

**What was not clean is the SECOND cycle.** #303 is the first structural loss
since v2.0.0 and it lands exactly on the film-scan shape: a scan is
`[real, thumbnail, IR]`, `--thumbnail-mode exclude` archives it as pages
`{0, 2}` (excluded thumbnails do not renumber real pages), and the decoded TIFF
is `[real, IR]` — so re-encoding it in place writes `{0, 1}` and strands
`_page2.jxl`. The group id was a hash of the SOURCE PATH alone, identical across
both runs, so the decoder pulled all three into one group and wrote a TIFF with
the IR page twice, reporting `0 errors` and exiting 0.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 303 | **A second archive cycle of a multi-page scan merges a leftover page.** `_make_group_id` hashed only the resolved source path, so two DIFFERENT splits of the same file claimed one group. **Reproduced end to end on a real `raw_scan_2` crop**: encode → decode → re-encode in place leaves `scan.jxl` + `scan_page1.jxl` + a stale `scan_page2.jxl`, and the decode of that folder produced `[real, IR, IR]` — a valid TIFF, so no integrity check, round-trip or checksum downstream can notice. Two existing defences did fire (the INCOMPLETE warning, and `--delete-source` keeping the sources), which is why nothing was destroyed, but the written TIFF was wrong and the run reported success | encoder + decoder | ✅ FIXED (three parts. (a) the group id now hashes the set of pages the split actually produces, so two runs whose output NAMES differ get different ids while a re-encode of an unchanged structure stays stable; (b) the decoder refuses to merge a group carrying more members than the split recorded — resolving it through `jxlphoto-srcsum`, which differs between encodes, and failing closed to standalone decodes + a real error when it cannot tell. That second half is what repairs archives ALREADY written by the old encoder, verified against one built with the pre-fix code; (c) the encoder names leftovers of a previous split at archive time, before the folder is ever decoded. Nothing is deleted automatically) |
| 304 | **"Incomplete group" covered two opposite cases with one message.** The check was `len(entries) != declared`, so *missing* pages and *extra* pages both became `truncated` with the same wording and the same advice — "point the run at the folder holding every page", which is the wrong instruction when the problem is a file that should not be there | decoder | ✅ FIXED (`< declared` stays `truncated`; `> declared` is its own path, handled by #303. The message for a resolved leftover names the file and says where it came from) |
| 305 | **A manifest that deletes never offered `--verify-roundtrip` or `--provenance`.** The `[D]` gateway is where those are asked, and `_wizard_run_from_manifest` does not go through it — it asks "delete originals?" for mode-8 rows and turns `delete_source` on for every entry. So the largest run the wrapper starts reached the unlink with the structural check alone. Step 7 disclosed `Verify round-trip: off`, which is honest but not the same as being able to turn it on | wrapper | ✅ FIXED (the block is now `_ask_delete_options(workflow, collapses, scope_label)`, shared by both paths. For a manifest the provenance question fires as soon as ONE entry collapses folder structure, and a legacy entry with no Mode cell counts as collapsing) |
| 306 | **Mode-6 manifests always paid a full recursive scan.** `_manifest_needs_collision_scan` returned `True` whenever the export marker sat BELOW the Source, which is the shape of the auto-generated "sync the whole library" manifest (`G:\2024`, `G:\2025`, `G:\2026`). Every run walked all three trees and resolved an output per TIFF before converting anything — to look for a collision that disjoint trees cannot produce, since those entries write inside their own Source | wrapper | ✅ FIXED (6/7 with the marker below the Source join the "writes inside its own Source" family, and that family is now checked for overlap rather than assumed disjoint — which is also strictly safer than before for modes 1/3/8, whose Sources were only WARNED about upstream) |
| 307 | **`Added JPEG preview ... with ICC` was printed unconditionally.** A page whose ICC was inherited is passed `None` on purpose, so the original's missing ICC tag is not invented — and the line claimed an ICC on every film-scan IR page | decoder | ✅ FIXED (the suffix follows `icc_data`) |
| 308 | **The transcoder wrote `CreatorTool` into an argfile unsanitised.** The encoder and decoder both wrap it in `_argfile_safe`; the transcoder had no such helper at all, so a multi-line `CreatorTool` copied from another program would split one argfile line into several bogus arguments | transcoder | ✅ FIXED (`_argfile_safe` added and applied. Also added to `SHARED_HELPERS` so the parity test keeps the three copies together) |
| 309 | **The `output` positional was documented as "mode 0 only".** Mode 2 honours it too — the README's own mode table shows it, and the wrapper's manifest warning says "only modes 0/2" | docs | ✅ FIXED (argparse help and README line corrected, and both now say what the other modes do instead) |
| 310 | **A decode preset advertised a distance it never uses.** `save_last_session` only overwrites `last_distance` when a run supplies one, so a JXL→JPEG preset carries the distance of whatever TIFF run came before it — and `_describe_session` tested `distance is not None` before quality, printing `d=0.05` for a decode | wrapper | ✅ FIXED (the choice follows the DIRECTION: distance for TIFF sources and `convert_lossy`, quality otherwise) |
| 311 | **Two readers of `dc:Relation` disagreed on a scalar value.** `_read_multipage_markers_batch` did `str(rel).replace(";", ",").split(",")` while `_read_source_markers_batch` — reading the same tag in all four scripts — used the whole string. A single user Relation like `Smith, John` was torn in two on the way in | decoder | ✅ FIXED (aligned on `[str(rel)]`) |
| 312 | **The cautious ICC test held its lock across the probe.** `_icc_test_lock` covered the cache read, two `cjxl` runs, two `djxl` runs (120 s timeout each) and the cache write, so every worker stopped dead the first time each profile appeared | encoder | ✅ FIXED (the lock covers only the cache's read-modify-write; the probe runs outside it, with a re-read before the store. Two threads racing on one unseen profile reach the same verdict — the benign race `_content_id_cache` already accepts) |

Regression tests: `tests/test_audit_round31.py` (20). Eighteen fail against the
pre-fix HEAD; the other two are controls that must pass on both sides (a group
id staying stable when the split shape does not change, and a TIFF preset still
showing its distance). `tests/test_audit_round23.py` was updated for #306: the
test that pinned "marker below the Source always needs the scan" now pins the
narrower rule, plus the nested-Sources case that still does.

---

## Round-30 audit (2026-08-13)

Full-repo audit of HEAD after v2.0.0, run against the real fixtures rather than
reasoned about: 16-bit Capture One exports, a 260 MB Z8 export, and the 756 MB
RGB+IR film scans (3 pages — RGB, thumbnail, IR `MASK`, 217 KB scanner ICC).

**The conversion core came out clean once more, and this time end to end.** Every
lossless round trip was pixel-identical with ICC, `SubfileType` and page
structure preserved, including the IR `MASK` page; JPEG↔JXL recovered
byte-identical with MD5 PASS; alpha, pure grayscale, 8-bit and CJK/accented
paths all survived. The v2.0.0 machinery held under real files too — the
cross-run provenance refusal, the incomplete-split KEEP, staging+delete, and the
scanner-ICC lossy workaround each did what the READMEs promise. All six findings
are around that core, and none of them deletes or corrupts a file.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 297 | **The delete confirmation counts the wrong FILES in mode 7.** `_count_origin_files` applied the export MARKER to the imported child module but never the SUBFOLDER, so `find_tiffs_mode7`/`find_jxls_mode7` ran with the script default (`""` = every subfolder). **Reproduced**: an `_EXPORT` holding `16B_TIFF`/`AdobeRGB`/`sRGB` with `--export-subfolder 16B_TIFF` announced 2 files (encoder) and 3 (decoder) for a run that converts 1 — and not a subset, a *disjoint* set, since `16B_TIFF` is itself a decoder-output name the unfiltered finder skips. This is the count printed in the "About to delete originals" panel, the second of the three gates, whose visible number is the documented way a wrong folder is caught before the HHMM token. Mode 7 is the Capture One workflow the READMEs call the most common. `_manifest_output_collisions` already applied both — the two sites disagreed | wrapper | ✅ FIXED (new `_with_child_marker(child, marker, subfolder)` context manager, used by BOTH sites so they cannot drift again. All three directions covered, including the transcoder branch, which filters inside `resolve_output_transcode` rather than in a finder) |
| 298 | **The manifest collision scan leaks the child's globals for the rest of the session.** It assigned `EXPORT_MARKER` and all three `EXPORT_*_SUBFOLDER` on the imported child modules and restored none of them — only `logger.disabled` was put back. The wrapper is a long-lived interactive process, so a manifest run with a custom marker left every later in-process use of that child reading the leaked value, which made #297's count depend on what had been run earlier in the same menu | wrapper | ✅ FIXED (the same `_with_child_marker`, entered on an `ExitStack` closed in the existing `finally`, so a resolver that raises cannot leave the module rewritten either) |
| 299 | **The opening banner announces the opposite of what the run does.** `--multipage-mode split_all` ignores `THUMBNAIL_MODE` by design and encodes every page, but the banner printed the raw setting — so a `split_all` run reported `Thumbnail: exclude` two lines above its own log of a written `*_thumbnail.jxl`. The README documents that line as showing the settings that are ACTIVE | encoder | ✅ FIXED (the label is derived from the effective policy: `include (forced by split_all)`. Every other mode still reports `THUMBNAIL_MODE` unchanged) |
| 300 | **The decoder README still documented the `MASK` demotion that was already fixed.** The film-scan section promised `SubfileType=4` (MASK) "is mapped to `PAGE` (`2`)". `_page_subfiletype_kwargs` has written the raw TIFF tag 254 for values `tifffile`'s enum rejects since that was corrected, so a scanner's IR page keeps its role — verified on the real scan, `4 → 4`. Missed by "docs: bring the READMEs up to v2.0.0" | docs | ✅ FIXED (the section states the real behaviour and marks the change, so someone reading it about their own film scans is not told their IR page is downgraded when it is not. The local `docs/RELEASE_v1.7.0.md` draft repeated the old claim and was corrected too rather than kept as a historical record — no copy of it survives to be found later. Those drafts are untracked: `chore: unpublish release notes from repo` (854e101) moved every one of them out of version control, so they live only on the author's machine and in the published GitHub Releases) |
| 301 | **The integrity gate's comment understates it by a whole page.** `_verify_tiff_integrity` says "Only the last strip/tile is decoded" while `tif.pages[-1].asarray()` decodes the entire page — measured at 187 MB and a full decode for a 93 MP scan page. Comment only; the behaviour is right and deliberate | decoder | ✅ FIXED (the comment says what it costs and why that is accepted: the gate runs once per output, serially, after the pool, and truncation lands on the last page, which is the one read) |
| 302 | **Redirected output makes every dependency icon identical.** The wrapper reconfigured its streams with `errors="replace"` and no `encoding`, so a REDIRECTED stdout fell back to the ANSI codepage where `✓`, `✗` and `⚠` are all unencodable — and all three became the same `?`. The status bar in a scheduled-task log therefore said nothing at all, which is the one place its only job is to be read. The three backend scripts already passed `encoding="utf-8"`; the wrapper's own comment claimed it did the same | wrapper | ✅ FIXED (`encoding="utf-8", errors="replace"`, matching the backends. The `errors` fallback still protects against anything else unencodable) |

Regression tests: `tests/test_audit_round30.py` (13). Ten of them fail against
the pre-fix HEAD; the other three are controls that must pass on both sides
(no-subfolder counting, the banner outside `split_all`, and the `MASK` tag
behaviour, which #300 only mis-documented).

---

## Round-29 audit (2026-08-08)

External audit of HEAD after round 28, verified item by item against the code
before anything was changed. The conversion core (pixels/ICC/multi-page) came
out clean again — every finding is in the orchestration added by rounds 27-28:
provenance, delete-in-any-mode, `--delete-skipped` and dry-run.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 277 | **Exit 2 means two different things and the wrapper reported both as the second.** argparse exits 2 on a rejected command line; the children exit 2 on a safety abort. A wrapper-built command no script could accept was reported as "Aborted by a safety check (e.g. duplicate output destinations)", sending the user to look for a collision that never existed. The manifest recap added "Nothing was deleted", which exit 2 also cannot promise — the disk-full abort fires part way through a run and completed entries did their own deleting | wrapper | ✅ FIXED (`_stream_child` keeps argparse's own `<prog>.py: error: ...` line, which is the only thing separating the two cases; both the single-run and the manifest paths report a rejected command line as what it is — nothing ran, nothing was touched, and it is a wrapper bug. The abort message no longer promises what it cannot know) |
| 278 | **`--provenance adopt` does not exist in the decoder or the transcoder, and the wrapper offered it for every direction.** Only the encoder declares it; the other two are `choices=["path", "content"]`. The wizard asked path/content/adopt in every collapsing mode, and all six emission sites passed the answer straight through — so a JXL→TIFF or JPEG↔JXL delete run built a command line that died at argparse before reading a file, reported as #277's fake safety abort. In a manifest it took every remaining entry with it. A saved session replayed the same `adopt` on later runs. The decoder's own `--none` warning told the user to pass `--provenance adopt` — an instruction impossible to follow. `docs/bug_tracking_since_v1.0.md` claimed #271 was fixed in all three scripts | wrapper, decoder, docs | ✅ FIXED (`_supports_provenance_adopt` gates the OFFER, not just the emission: the wizard lists adopt only for TIFF→JXL. The six emission sites collapse into one `_append_provenance_flags`, which downgrades a stored `adopt` to the strict `path` and says so — the safe direction, since `path` refuses and deletes nothing where adopt would have been argparse exit 2. The decoder's `--none` warning now states the real consequence and that it has no adopt. #271's scope corrected to encoder-only; `--provenance` documented in all three READMEs) |
| 279 | **`--dry-run` modifies the archive it is simulating over.** The encoder's provenance block sits ~90 lines above the dry-run gate, so `--dry-run --provenance adopt` ran the full adopt scan (a decode of every unmarked output) and then wrote `jxlphoto-src`/`jxlphoto-srcsum` into real JXLs with `exiftool -overwrite_original`. Reproduced on a real archive. Same class as #235. The block also sits above the delete confirmation, so declining it (exit 3) left the files stamped anyway | encoder | ✅ FIXED (a dry run neither scans nor stamps — it reports how many outputs carry no record and states that the count is an UPPER BOUND, since the scan a real run performs can still refuse them. The stamping moved below BOTH gates: `--dry-run` never reaches it, and a declined confirmation exits 3 with the archive untouched. What to stamp is still decided in the same place, so the healing pass is unchanged for a confirmed run) |
| 280 | **Mode 0 with an output folder collapses structure, and nothing guarded it.** `_COLLAPSING_MODES = {2,4,5,6,7}` in all four files, but mode 0 honours the output folder (`resolve_output`: `if input_root != jxl_path.parent`) and then writes every file into it, flat — exactly what mode 2 does. Mode 0 is also FLAT, so `_abort_on_duplicate_outputs` never sees the clash: the recorded marker is the only defence there is. **Reproduced end to end**: A decoded to `out/foto.tif` with its JXL deleted, then B (same filename, different photo) overwrote `out/foto.tif` and had its JXL deleted too — `1 OK, 1 overwrites, Sources DELETED: 1`, and A's photo gone for good. Exactly #268 | encoder, decoder, transcoder, wrapper | ✅ FIXED (new shared `_run_collapses_structure(mode, output_arg, source_root)` in all four files, in `SHARED_HELPERS`. Mode 0 counts as collapsing only when an output folder was given AND it differs from the source folder — mode 0 IN PLACE stays unguarded on purpose, since demanding a marker where nothing can collide is #271's dead end again. The `--strip` and `--none` warnings name the new case too) |
| 281 | **`cmd_auto` swallows provenance refusals (#272 was fixed in two of three commands).** `_process_file_group` subtracts `_refused` from the progress total and nothing else: `tally` starts at `err: 0, failures: []`, and the `if not pairs` early return hands back zeros. An auto run that refused every file exited 0 with an empty failure list, so a scheduled job saw a clean run and only the log said otherwise. `cmd_transcode` and `cmd_convert` both do `err = len(_refused)` | transcoder | ✅ FIXED (the refusals seed the tally and the empty-`pairs` return, exactly as the two sibling commands do, so they reach the exit code and the `failures` list the wrapper's recap reads. The dry-run return keeps reporting zeros, matching the siblings — whether a simulation should report the refusals it PREDICTS is a separate open question for all three) |
| 282 | **A multi-page split arriving with pages MISSING is decoded and its sources deleted.** Only a group of exactly ONE member that was not page 0 was detected (`len(entries_sorted) == 1`). A three-page split arriving as pages `{0,1}` decoded to a valid two-page TIFF — nothing downstream can tell it is short — and `--delete-source` deleted both JXLs. **Reproduced against the shipped code**: `Done: 1 OK, 0 errors`, `Sources DELETED: 2`, third page gone for good. Also reproduced on the real 756 MB RGB+IR scan by removing its IR page | encoder, decoder | ✅ FIXED (new `jxlphoto-pages:<N>` marker: every page of a split records how many the split produced, and a group whose members do not add up is reported and its sources KEPT. **The count is the only sound test** — a GAP in the page numbers is not evidence, because `--thumbnail-mode exclude` leaves the real pages on their ORIGINAL indices, so the ordinary film-scan shape `[real, thumb, real]` archives completely and correctly as pages `{0, 2}`; treating that as incomplete would refuse the commonest scan there is (verified on the real fixture, which is exactly that shape). Archives with no count are NOT refused — "cannot tell" is not "incomplete", per #271 — and the count-free lone-fragment check is unchanged. `--allow-incomplete-groups` deletes anyway, for a page that is genuinely gone; it never changes what is DECODED, and the warning naming the missing pages prints either way) |
| 283 | **A failed move out of staging leaves a truncated file at the destination, with a fresh mtime.** Cross-volume `shutil.move` is copy-then-unlink, so ENOSPC part way through leaves a partial output — and smart-sync compares timestamps, sees something newer than the source, and skips the reconversion forever. The complete copy was in staging the whole time. A destination volume that is simply full also produced one `MOVE FAILED` line per remaining file instead of latching the disk-full abort the scripts already have | encoder, decoder, transcoder | ✅ FIXED (new shared `_promote_from_staging`, in `SHARED_HELPERS`, replacing all four hand-written copies. It removes whatever landed at the destination — only when the staging copy survived, since an empty staging means the move actually completed — and calls `_abort_if_disk_full`. A locked or read-only destination still costs one file, not the run: "cannot tell" is never reported as "disk full") |
| 284 | **The lossy `--delete-skipped` confirmation never fires on a manifest run.** `execute_workflow` dispatches mode 99 BEFORE calling `_confirm_lossy_delete_skipped`, and `_execute_manifest_workflow` never called it — so the extra gate for the one combination with no provenance of any kind vanished for exactly the runs that touch the most files | wrapper | ✅ FIXED (called on the manifest path too, before the HHMM token. The gate is idempotent via `_lossy_skip_confirmed`, so it is still asked once per run, and it turns `delete_skipped` off in the very dict the cmd builder reads) |
| 285 | **The manifest delete offer asks about mode 8 and applies to every entry.** There is one `delete_source` for the whole workflow and the cmd builder appends `--delete-source` to EVERY entry, which the children now honour in every mode — so a manifest of mode-8 rows plus mode-3 rows asked "Manifest contains DELETE-mode (8) entries" and then deleted the mode-3 sources as well | wrapper | ✅ FIXED (the question describes what actually happens: it names the entry count and the other modes whose originals go too. Per-entry delete flags were deliberately NOT added — the manifest format has no column for it, and inventing one to match a mis-worded prompt is the wrong way round) |
| 286 | **The `[D]` count preview ignores the export marker for the transcoder directions.** #269 fixed the over-count by asking the child's own finder, but the transcoder has no mode-6/7 finder — it scans everything and drops non-marker files by returning None from `resolve_output_transcode` — so JPEG↔JXL kept the raw extension count and announced 23 files for a run that touches 3 | wrapper | ✅ FIXED (the extension scan is filtered through the child's own resolver, which is what actually drops them. It returns a path in every other mode, so nothing changes there; the module's `EXPORT_MARKER` is restored afterwards) |
| 287 | **Staging checksums are filed by output FILENAME.** `dest_map[final_out.name]` collapses two sources with the same basename — `a/photo.jpg` and `b/photo.jpg`, both becoming `photo.jxl` in different destination folders — to one key: both hashes were filed under one folder and the other got NONE (verified: folder `a` ended with an empty `checksums.md5`). The "unmatched" fallback then appended lines to the first successful task's folder, claiming coverage of a file that folder never received, so a later decode there verifies a good file against a foreign hash and reports MD5-FAIL | transcoder | ✅ FIXED (the md5 is already in each result, so nothing is parsed back: each checksum is written to the folder its own output landed in, and only for outputs that actually reached `moved_finals` — a checksum must never claim coverage of a file still in staging) |
| 288 | **Two gates the three scripts disagreed on.** The transcoder's libjxl check tested `(0, 11)` while its message named 0.11.2, so cjxl 0.11.0/0.11.1 passed in silence there and were warned about by the other two; and its `_get_exiftool_cmd` ordered the candidates differently, so a machine carrying both `exiftool-k` and `exiftool(-k)` got a different binary from this script than from the others | transcoder | ✅ FIXED (patch level checked, for djxl as well as cjxl; candidate order aligned. `_get_exiftool_cmd`, `_tool_at_least` and `_promote_from_staging` added to `SHARED_HELPERS`. `_cjxl_buffering_flag` is deliberately NOT unified — the transcoder invokes the bare `cjxl` everywhere and must version-check the binary it actually runs, while the encoder has a configurable path; both copies now say so, per the parity test's own rule for deliberate differences) |
| 289 | `--mode 1` ignores the output positional. The encoder and decoder have warned about that since v1.9.3; the transcoder silently discarded it, which looked like the destination had been honored | transcoder | ✅ FIXED (same warning, naming the folder the outputs actually go to) |
| 290 | **The low-severity batch.** None destroys data; each makes the tool lie a little. (a) `_read_source_markers_batch` matched exiftool's `SourceFile` without normcase, so a recased path left both markers None — read downstream as "no marker at all" and refused as "written by an older version", a reason that sends the user after the wrong problem. (b) `--dry-run` CREATED `TEMP_DIR` and the staging folder while validating them. (c) `--provenance` and `--no-adopt-scan` were inert without `--delete-source` (and `--provenance` outside a collapsing mode) with nothing said. (d) The dry-run summary reported `errors: 0` beside a non-empty `failures` list. (e) `_delete_stats` was never reset between runs in one process, so a second run inherited the first one's deletion totals. (f) The transcoder logged `Sources DELETED: 0 \| kept by a gate: 0` at the TOP of every run, from `setup_logger`. (g) `_file_content_id` re-hashed the whole source once per PAGE — 2.1 GB of reads for a 700 MB three-page scan. (h) The delete gate's mode-6/7 line hardcoded `16B_JXL` for every direction, so a JXL→TIFF run was told its originals would land somewhere they never do. (i) A hand-edited config whose `presets` is a list, or one preset saved as a string, took down the preset menu, `--list-presets` and the main-menu counter with a traceback. (j) `_last_child_summary` was only cleared on the manifest path, so a single run whose child died before emitting one reported the PREVIOUS run's numbers. (k) The manifest collision guard used the lossless resolver for the lossy convert directions | all four | ✅ FIXED (each with a regression test in `tests/test_round29_lows.py`; the content-id cache is keyed on path+size+mtime so a source edited mid-run is never served a stale hash. (k) never produced a wrong VERDICT — both entries were resolved by the same wrong function and the difference is a constant folder name — but it is fixed so the next per-direction rule added to either resolver does not inherit a guard that disagrees with the run) |
| — | **Declined:** a missing external tool exits 1 in all three scripts, and the audit suggested 2 ("nothing ran"). Left at 1: all three already agree, and after #277 the wrapper reports exit 2 as a safety abort, so the change would swap one misleading message for another. The exit-code contract deserves its own pass, not a drive-by in a low-severity batch | — | ⏸️ NOT CHANGED (deliberate) |
| 291 | **The new mode-1 warning names the wrong folder.** It picked the subfolder from `auto_decode`, which `determine_command` returns False for the CONVERT command even when converting a JXL, so a lossy JXL→JPEG run was told `converted_jxl/` while it writes `recovered_jpeg/`. It also ignored `--output-name`, which overrides the folder for convert modes 1 and 3 | transcoder | ✅ FIXED (and the deeper problem it exposed: for a DIRECTORY input the convert direction is not knowable in `main()` at all — `cmd_convert` scans first and falls back to `from_jxl` only when the folder holds no JPEG/PNG. It now names the folder exactly where it can (transcode, single file, `--output-name`) and says the content decides where it cannot, instead of guessing) |
| 292 | **The new inert-flag warnings hand-wrote the collapse test.** `mode == 0 and args.output is not None` instead of `_run_collapses_structure`, the predicate added in #280 two commits earlier. Mode 0 with an output folder EQUAL to the source writes in place and collapses nothing, so the ad-hoc test warned about `--strip`/`--none` where there was nothing to warn about and stayed silent about an inert `--provenance` | encoder, decoder | ✅ FIXED (all three sites ask the predicate) |
| 293 | **The rewritten staging-checksum block deletes the staging `checksums.md5` even when a move failed.** #287 correctly refuses to file a checksum for an output still in staging — and then threw away the only other copy of that hash, so a file recovered from staging by hand had lost its provenance for good | transcoder | ✅ FIXED (the staging db is kept, and its location logged, when any output is stranded; still swept when every one was promoted) |
| 294 | **The `--allow-incomplete-groups` banner points the wrong way, and the advice does not fit every case.** It said the affected groups are "named above" when they are named below (the banner is printed during flag validation, the groups are built later); and both the group warning and the delete gate's KEEP line told the disagreeing-markers case to "re-run against the folder holding every page", which sends the user after a page that may not be missing at all | decoder | ✅ FIXED (`_incomplete_groups` carries the KIND — truncated vs inconsistent — so the group warning and the KEEP line both give advice that matches. The KEEP line was a second site the audit did not name) |
| 295 | **`_confirm_lossy_delete_skipped` documents a contract it does not have.** Annotated `-> bool` and documented as returning False on cancel, which no path ever did, so `if not ...: return False` at both call sites was dead code stating a rule that does not exist. Its `input()` had no `EOFError` guard either, so a closed stdin raised out of a DELETE gate instead of declining | wrapper | ✅ FIXED (`-> None`, the docstring states what it really does, the dead guards are gone, and EOF/Ctrl+C count as declining — which turns `delete_skipped` off and keeps the originals, like every other gate here) |
| 296 | `_DEFAULT_INFO` lost the `pages` key added to the marker dicts in #282. Harmless today only because that one key is read with `.get()` while every other is read by index — a `KeyError` waiting for whoever follows the surrounding pattern | decoder | ✅ FIXED (found while verifying the audit's list, not reported by it) |

**On #290's claim of coverage:** the row above said "each with a regression
test", and two items did not have one — (j) `_last_child_summary` and (k) the
resolver-by-direction in the collision guard. Both were verified by reading and
neither was pinned by a test, which is exactly the gap that lets a fix rot. They
have tests now; the claim is true as written. Flagged by the same follow-up
audit that found #291-#295.

**Still open after this round:** the decoder and the transcoder have no
migration path for an archive written before the markers existed (#271's gap,
now stated honestly instead of pointing at a flag that does not exist). Porting
adopt to the decoder is mechanical — decode the JXL, compare against the
existing TIFF, which is real proof. The transcoder's lossless JXL→JPEG path has
proof too (jbrd/MD5), but its lossy convert directions have none, so what
"adopt" would even mean there is a design question, not a port.

---

## Round-28 audit (2026-08-07)

Full audit after round 27, weighted towards anything that can destroy
irreplaceable data. **The codec paths are clean**: four real fixtures (Capture
One 16-bit, a Z8 export, and two film scans including the 756 MB 3-page RGB+IR
one) round-trip with every real page pixel-identical, the ICC byte-identical and
`SubfileType` preserved (0 and 4). Provenance markers are present on every real
output, including both pages of a multi-page split.

Everything below is in the provenance layer added in round 27 — five of the six
are consequences of that work. **All six are fixed.** 23 new regression tests
(`tests/test_provenance_adopt.py`); full suite 815 → 830.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 271 | **A pre-existing archive is refused outright, with no way forward.** Any output written before the markers existed has none, so `_provenance_ok` returns False and every file is refused: `REFUSING 3 file(s) ... no provenance marker (archived by an older version)`. That is EVERY archive anyone already owns. The message offers "rename them, pick a mode that keeps folder structure, or drop --delete-source" — none of which lets an existing library carry on being archived. Fail-closed is right; having no migration path is not | encoder | ✅ FIXED (`--provenance adopt`, **encoder only**. It resolves ONLY the "I cannot tell" case and PROVES the pairing rather than assuming it: each unmarked output is decoded and compared against its source — the adopt scan, ON by default — and then STAMPED, so the archive heals in a single pass and the strict check applies from the next run on. A MISMATCHING marker is still refused: adopt never relaxes "I can tell it is wrong". `--no-adopt-scan` trades the proof for speed, warning per file. The encoder's strict refusal message names `--provenance adopt` as the way forward. The decoder and the transcoder declare `choices=["path", "content"]` and have NO adopt: an archive written by them before the markers existed still has no migration path, and the wrapper no longer offers a flag they reject — see #278 and #282)
| 272 | **Refused files exit 0.** `provenance_blocked` is dropped from `all_items` and never reaches `err`, so a run that refused every file exits 0. A scheduled job sees a clean run; only the log says otherwise. Verified: 3 files refused, exit code 0 | encoder, decoder, transcoder | ✅ FIXED (a refusal is a failure: it lands in `err`, in the summary's `failures` list — so the wrapper's manifest recap shows it — and the run exits 1. Verified: the same refusal that exited 0 now exits 1)
| 273 | **`--strip` silently disables the provenance record.** `build_metadata_injection_args` returns early under `strip_metadata`, before the marker lines, so a stripped archive carries none — and is then refused by #271's path on the next run. Nothing warns. Verified empirically | encoder | ✅ FIXED (warns. `--strip` promises no metadata and the marker IS metadata, so writing it anyway would break the flag's contract — instead the run says plainly that these outputs carry no record and that a later delete run in a collapsing mode will refuse them until `--provenance adopt`. Only fires where it can bite: delete armed, or a collapsing mode)
| 274 | **The decoder's `--none` mode does the same.** `copy_metadata` is skipped entirely for `strategy == 'none'`, and the marker is written inside it. Verified: normal decode → marker present, `--none` → absent | decoder | ✅ FIXED (same treatment: `--none` keeps the v1.6.0 minimal-metadata contract and the marker is XMP, so the warning names the consequence rather than quietly breaking the contract)
| 275 | **The transcoder honours `--provenance` but nothing ever passes it.** The wrapper emits the flag only in the encoder and decoder branches, and `[D]` asks the question only when both origin and dest are TIFF/JXL — so every JPEG↔JXL run from the wizard is stuck on the default `path`, with no way to pick `content` after moving folders | wrapper | ✅ FIXED (the wrapper emits `--provenance` in the transcoder branches too, and `[D]` asks the question for EVERY direction whose layout collapses folders, not just the TIFF ones)
| 276 | The decoder writes the marker in its OWN exiftool call, after the dc:Relation rewrite, so every output costs one extra process spawn (~100 ms). On a 5 000-file library that is minutes of pure overhead, and it folds naturally into the rewrite that already runs | decoder | ✅ FIXED (the clear stays its own invocation — `-XMP-dc:Relation=` and `+=` in one exiftool call do NOT sequence as clear-then-append for a list tag, and the stale internal markers survived; the leak test caught it — but everything ADDED now goes in a single call: two invocations instead of three, one instead of two when there is nothing to clear)

---

## Round-27 audit (2026-08-07)

Full-toolkit audit after the delete/verify work. Recorded BEFORE fixing so a
later regression check has something to compare against.

All five are fixed. 38 new regression tests across
`tests/test_provenance.py` and `tests/test_delete_reporting.py`; full suite
797 → 815. Every fix was proven against the pre-fix tree first.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 266 | **Deletions never reach the run summary.** `deleted`/`deleted_skipped` are locals in `process_group`; nothing propagates them, so `emit_summary_json` has no count and the wrapper's end-of-manifest recap never says how many originals were removed. A 20-entry manifest can delete 50 000 masters and the recap shows only OK/ovw/skip/corrupt/err. Sources KEPT by a refusing gate (integrity, round-trip, checksum mismatch) are likewise per-file WARNING lines that no summary aggregates | encoder, decoder, transcoder, wrapper | ✅ FIXED (a module-level `_delete_stats` in each of the three scripts feeds `emit_summary_json`: sources deleted, of which already archived, and sources KEPT by a refusing gate — the number that says something needs looking at. The wrapper's recap gives them their own undimmed line above the rest, because burying an irreversible count among "Thumbnails excluded" made a run that removed 50 000 masters look like one that removed none)
| 267 | **`--dry-run` does not preview the deletions.** A dry run of `--delete-source` prints the planned outputs and stops; not one line says deletion is armed or how many sources would go. Only the `--delete-skipped` subset is previewed (encoder and decoder; the transcoder has no preview at all). The dry run is exactly where this is checked | encoder, decoder, transcoder | ✅ FIXED (every dry run that has `--delete-source` armed now says so, with the count and the gates that stand in front of it — encoder, decoder and all three transcoder entry points)
| 268 | **Cross-RUN output collision destroys data in the collapsing modes.** `_abort_on_duplicate_outputs` only sees collisions WITHIN one run. In modes 2/4/5/6/7 the output path drops folder structure, so a file added later in a different folder resolves to the same output. Reproduced: mode 5, `root/A/foto.tif` archived and deleted; later `root/B/foto.tif` (different image, same stem) is newer than the archive, so smart sync RECONVERTS over it and deletes B too. **A's photo then exists nowhere** — its TIFF was deleted in run 1 and its JXL overwritten in run 2. The log said "1 overwrites". `--verify-roundtrip` does NOT help: B verifies correctly against B. The commit that opened deletion to every mode claimed `_abort_on_duplicate_outputs` "keeps the collapsing modes safe" — true within a run, false across runs | encoder, decoder, transcoder | ✅ FIXED in ALL THREE (every output records WHICH source made it: `jxlphoto-src:` = location, `jxlphoto-srcsum:` = image, both written always since the content id is hashed from the array already in memory. With `--delete-source` in a collapsing mode, an EXISTING output whose marker does not match the source about to replace it is refused: not converted, not overwritten, nothing deleted. `--provenance path` (default) compares the location — free, and survives re-exporting in place; `--provenance content` also accepts a matching image, so it survives MOVED folders, at the cost of reading each source. content is deliberately a SUPERSET of path: content alone would refuse a legitimately re-edited file and break the sync workflow. The decoder records the same markers; the transcoder does too, except on the LOSSLESS JXL→JPEG path, whose output must stay byte-identical and therefore cannot carry one — there `checksums.md5` already holds the original JPEG's hash keyed by the JXL, which is a stronger proof. The three helper copies are identical and enforced by `tests/test_helper_parity.py`, which caught the drift immediately) |
| 269 | **The `[D]` confirmation over-counts for modes 6/7.** `_count_origin_files` counts by extension (flat for 0/1, recursive otherwise) and ignores the marker filter and the tool-output filters, so gate 2 announced "23 TIFF file(s)" for a mode-6 run that touches 3. The count is the whole point of that gate — it is what makes a wrong folder visible before the token is charged | wrapper | ✅ FIXED (`_count_origin_files` asks the CHILD'S OWN finder — `find_tiffs_mode6/7`, `find_jxls_mode6/7`, the flat and recursive ones — honouring the configured export marker and putting the child's global back afterwards. Mode 6 on the same tree now reports 3, not 23)
| 270 | Minor delete-reporting inconsistencies: the encoder labels a MIXED source (one page skipped, one freshly converted) as "already archived" because `skipped_finals` is merely non-empty; and `deleted_skipped` is tracked only in `process_group_transcode`, so the transcoder's two lossy paths never print the "(N already archived)" total | encoder, transcoder | ✅ FIXED ("already archived" only when NOTHING was written for that source this run; a mixed source reads "partly already archived". All three scripts count the archived subset)

---

## Round-26 audit (2026-08-07)

An audit of what the delete/verify work itself changed, rather than of the
toolkit at large. **Five of the six findings were introduced by that work**, and
the suite was green for all of them — every one sat in a gap the new tests did
not cover.

32 new regression tests; full suite 731 → 763.

### Unreachable feature

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 260 | **`[D]` existed in only ONE of the three mode selectors.** The `choice == "8"` arming was removed from all three at once, but `[D]` was added to the Step-4 menu alone — so Auto Mode → "pick manually" (`_wizard_select_mode_manual`) and the `?` detail view (`_show_mode_details_and_select`) lost the delete workflow ENTIRELY, with no hint that it existed. Worse than a dead end: typing `D` there looped forever, because the key was not in `valid_choices` and the prompt just re-asked | wrapper | ✅ FIXED (`_DELETE_CHOICE` + `_handle_mode_choice` + `_delete_entry_line` are shared by all three; the menus keep their own presentation, only the CHOICE is common. `tests/test_delete_skipped_children.py` enumerates the selectors and asserts each routes `D`, still takes a plain layout, and never arms delete on mode 8 — so a fourth selector cannot quietly skip it) |

### Wrong information on screen

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 261 | **The abort said "nothing was deleted" and then deleted on the next line.** `_signal_abort` logs during the pool; the delete gate runs after the pool drains, so sources whose output was written and verified BEFORE the abort latched are still removed. The behaviour is right — each one passed every gate — but the message flatly contradicted the log below it. Pre-existing for mode 8; round 25 widened it to every mode and to `--delete-skipped` | encoder, decoder, transcoder | ✅ FIXED (the message now says queued files were not attempted and that already-verified sources may still be deleted below. Suppressing the deletes instead would strand a whole run's worth of archived masters for no safety gain) |
| 262 | **Mode 8 was still painted red with "⚠️ WARNING!" in four places, while `[D]` — the entry that actually deletes — was a plain line.** Mode 8 no longer deletes anything; the danger colour pointed at the safe option and away from the destructive one. Same class as #250, which fixed the Step-7 summary and missed the Step-4 menus | wrapper | ✅ FIXED (red and the warning move to `[D]`; mode 8 reads "In-place recursive" and its detail panel says the originals are kept) |
| 265 | A comment still explained the mode-8 delete arming that had been deleted | wrapper | ✅ FIXED |

### Gates

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 263 | **`--delete-skipped` made `--delete-s` an ambiguous abbreviation.** argparse rejects it outright, so a preset carrying it in expert flags now: charged the HHMM token (`_flags_request_delete` still matched it against `--delete-source`), launched the child, and died on "ambiguous option". A silent regression for anything already saved | wrapper | ✅ FIXED (`_flags_request_delete` no longer claims a prefix that also matches `--delete-skipped`; `_flags_ambiguous_delete` reports it and `execute_workflow` refuses BEFORE any gate, telling the user to spell the flag out) |
| 264 | **The lossy `delete_skipped` confirmation lived inside `[D]` only.** "Repeat last workflow" and presets rebuild `advanced_options` from the stored session and never walk through the wizard, so the extra gate for the one direction that can prove nothing was skipped there. The HHMM token was still charged, so it was not unprotected — but the gate was not universal | wrapper | ✅ FIXED (`_confirm_lossy_delete_skipped` runs at execution time, covering wizard, repeat and preset alike; `[D]` marks the workflow so it is never asked twice, and a dry run never asks) |

---

## Round-25 audit (2026-08-06)

Four-script audit, wrapper last. 24 new regression tests
(`tests/test_audit_round25.py`); full suite went 627 → 651. Every fix was
proven against the pre-fix code first: 17 of the 24 fail on the v1.9.3 tree,
the other 7 are deliberate "do not over-fix" guards (valid modes 0-8, split
mode's existing thumbnail accounting, a single-page TIFF with no thumbnail,
non-TIFF directions, per-folder staging flush, a complete group still
deleting, explicit Mode cells).

The codec paths came out clean again and were re-validated end to end after
the edits, against the real files rather than fixtures: the 739 MB 3-page
RGB+IR scan round-trips with the RGB page AND the `SubfileType=4` IR page
pixel-identical and the 217 KB scanner ICC byte-identical, and a Capture One
16-bit ProPhoto export round-trips pixel-identical with its preview page
restored. A two-folder mode-3 decode with staging and a two-folder JPEG↔JXL
transcode (MD5 PASS both ways) exercised the new single-pool paths on real
files.

### Crash

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 252 | **The transcoder was the only script whose `--mode` had no `choices`.** `--mode 9` (or `-1`, or `42`) sailed through argparse and died inside `resolve_output_transcode` with a raw `ValueError` traceback — after `setup_logger()`, the settings header and `Files found: N` had already been printed, so it read as a mid-run crash rather than a bad flag. Reachable from the wrapper too: expert flags are appended to the child's argv verbatim. The encoder has had `choices=[0..8]` and the decoder `choices=range(9)` all along | transcoder | ✅ FIXED (`choices=range(9)`; `default=None` kept, since `main()` picks `TRANSCODE_DEFAULT_MODE`/`CONVERT_DEFAULT_MODE` from it. Exit 2 = invalid arguments, per the documented table) |

### Silent data drop

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 253 | **`--multipage-mode skip` discarded thumbnail pages without a single word.** `skip` refuses genuinely multi-page files, so a TIFF with ONE real page sails through it — but its embedded preview does not, and the `skip` planner never touched `_thumbnails_dropped` or `_discarded_thumb_sources`. No summary line, no `extras["Thumbnails excluded"]` for the wrapper's recap, and in mode 8 + delete the `(embedded thumbnail page not encoded)` note — the one thing that warns the decoded TIFF will not have that page back — never fired. That is the shape of **every** file in the Capture One fixtures and of the film scans, so on a real library this was silent on every file. Reproduced against the real `_DSC0003_ProPhoto-g22_v1.tif` | encoder | ✅ FIXED (`_record_dropped_thumbnails` is now the single accounting path for both the `split` and `skip` planners, so the two cannot drift again; the summary names `--multipage-mode skip` and points at `split_all`, because `--thumbnail-mode include` does nothing in skip mode) |

### Delete gates

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 258 | **A marked multi-page group arriving with pages MISSING decoded to a valid one-page TIFF, and mode 8 deleted the JXL for it.** `collect_multipage_groups` groups on whatever files the run was given, so decoding `scan_page2.jxl` alone (a single-file input, or a folder holding only part of a split) produced `scan_page2.tif` and, with `--delete-source`, removed the source. Every downstream check passes — the file that was written IS complete — so nothing could notice. Same blind spot the encoder closed with `_discarded_real_page_sources` | decoder | ✅ FIXED (a marked group whose only member is not page 0 is logged as INCOMPLETE and recorded in `_incomplete_groups`; the mode-8 gate refuses it, fail-closed. A lone page 0 is the ordinary single-output case and is untouched) |

### Wrong information on screen

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 254 | **The Auto Mode report printed the display SAMPLE as the subfolder count.** `analyze()` stores the real count in `subfolder_count` and truncates `subfolders` to five for display — the fix #248 made for `_recommend` and missed here — so a tree with 12 shoots reported `Subfolders: 5` and `... and 2 more`. The mode-4 heuristic read `subfolders[:3]` of that same sample, so a `*_TIFF` folder sorted past position 5 never got the rename mode recommended | wrapper | ✅ FIXED (report uses `subfolder_count`; `analyze()` also exports `subfolder_names` — every immediate subfolder — and the mode-4 heuristic decides on that, not on a display sample) |
| 255 | **The plain-text Step-7 manifest summary dropped the whole Config line.** The `rich` branch has always rendered `extra_info`; the non-`rich` branch printed Mode/Manifest/Entries/Workers and went straight to `Type YES`. On a terminal without `rich`, a manifest that deletes originals asked for confirmation without ever saying so — `DELETE SOURCE: ON (!)`, `DRY RUN`, staging and the expert-flags warning were all invisible. Same class as #163/#168. Neither branch showed the multi-page line either, although its whole purpose is to be the last word on what happens to extra pages before YES — and a manifest is the largest run the wrapper starts | wrapper | ✅ FIXED (plain-text branch prints `Config:`; both branches print `Multi-page TIFF:` for TIFF→JXL, with the same yellow flag on the page-dropping choices) |
| 257 | `cmd_auto` folded `"reconvert"` into `ok` and never counted it, then passed `overwritten=0` to `record_summary()`. The wrapper's manifest recap showed `ovw 0` for every JXL↔JPEG auto entry, even on a pass that reconverted the whole folder. `cmd_transcode` and `cmd_convert` both report it | transcoder | ✅ FIXED (tallied like the other two; the AUTO MODE complete line shows it as well) |

### Performance parity

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 256 | **The decoder and the transcoder still drained the worker pool at every output-folder boundary.** The encoder fixed exactly this in v1.8.2 (#490) and measured it: 10s in a single folder vs 33s spread over eight, on eight real 45 MP TIFFs. Both other scripts still ran `for dest_folder, group_pairs in groups.items(): process_group_*(...)` — one pool per folder — and modes 3/5/6/7 create one output folder per shoot, so a library decode ran at a fraction of `--workers` (four call sites: decoder `main`, `cmd_transcode`, `cmd_convert`, `_process_file_group`) | decoder, transcoder | ✅ FIXED (one pool per run, with the encoder's per-destination flush ported over: each folder's outputs leave staging the moment that folder's last file lands, so staging still never holds the whole batch. Verified on real files: a two-folder mode-3 decode ran both folders concurrently and drained staging per folder) |

### Latent

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 259 | **The three manifest guards ran on the RAW manifest mode while the run used the DETECTED one.** A legacy manifest (no Mode cell) reaches `_manifest_source_overlaps` / `_manifest_needs_collision_scan` / `_manifest_output_collisions` as `mode=None`, so the collision scan falls back to a flat-Destination model — but `_execute_manifest_workflow` then runs those entries through `detect_mode_for_entry`, which resolves them to 0/6/7. For anything detected as 6/7 the guard was checking a folder the child never writes to | wrapper | ✅ FIXED (modes are resolved ONCE, up front, and the same resolved list feeds the guards, the mode-8 gate, the run loop and the not-started recap. Explicit Mode cells are returned unchanged by `detect_mode_for_entry`, so nothing about non-legacy manifests moves) |

---

## Round-24 audit (2026-08-06)

Four-script audit, wrapper last. 40 new regression tests
(`tests/test_audit_round24.py`); full suite went 587 → 627. Every fix was
proven against the pre-fix code first: 31 of the 40 fail on the v1.9.2 tree,
the other 9 are deliberate "do not over-fix" guards (mode 0 in-place, mode 8,
disjoint folders, identical Sources, legacy `None` modes, valid ranges).

The codec paths came out clean again and were re-validated end to end after the
edits: lossless TIFF→JXL→TIFF is pixel-identical on a Capture One 16-bit
ProPhoto export, and the 739 MB 3-page RGB+IR scan round-trips
`SubfileType 0/1/4` exactly. Everything below is the wrapper's manifest layer
and the child→wrapper summary contract.

### Data-safety

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 242 | **The manifest collision guard was still blind for mode 0.** #234 re-opened the (expensive) scan for mode 0 on the correct premise that mode 0 HONORS the Destination column — but `_manifest_output_collisions`' resolver still returned `f.parent` for it, so the scan ran and found nothing. Two entries sharing one Destination collapsed onto a single output: reproduced end to end with the real encoder, entry 2 logging `SKIP (sync: JXL up to date)` and the run exiting 0. Applies to all three directions | wrapper | ✅ FIXED (mode 0 resolves through the Destination cell, like mode 2; mode 8 keeps its own in-place branch. Mode 0 is flat, so `f.parent == src_root` and Destination == Source resolves identically) |
| 243 | **Auto-generated manifests for the RECURSIVE modes processed every file several times.** `compute_folder_mappings` emits one entry per folder holding origin files, but modes 3/4/5 make the child walk the whole tree from each Source — so the root entry already covered every subfolder entry. N child processes writing the same outputs, decided by sync-mtime luck | wrapper | ✅ FIXED (`_outermost_with_counts` keeps only the outermost folders and folds the dropped folders' counts into their parent, so the preview stays honest; modes 4/5 exclude the root as an ancestor too, since it is not an eligible entry there) |

### Blocking / false refusals

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 244 | **The overlap guard ignored the mode and flagged nested Sources in the FLAT modes.** Modes 0/1 are non-recursive in all three children, so `root` next to `root/sub1` cannot hand the same file to two processes — but `_manifest_source_overlaps` compared paths only. Every mode-0/1 manifest the wrapper's own Auto Mode generates with files in the scan root triggered it; **unattended (`--run-preset`) that is a hard refusal**, so a scheduled mode-0 manifest preset simply never ran | wrapper | ✅ FIXED (nesting only counts when the CONTAINING entry's mode recurses; identical Sources always count; a legacy manifest with no Mode cell is treated as recursive — fail closed) |
| 245 | **`_session_number_error` blessed `"7.0"` and every consumer then did a plain `int()`/`str()`.** `_as_exact_int` accepts `7.0` and `"7"` on purpose (Excel and hand-edited JSON produce both), but `int("8.0")` raises — a raw ValueError traceback out of a repeat/preset run — and `--workers 8.0` reached the CHILD's argparse as a command line the user never typed. A mode stored as the NUMBER `99` also failed the `== "99"` manifest test and fell through to "No manifest entries found!" | wrapper | ✅ FIXED (`_session_int` coerces what the validator blesses; used by `_run_saved_session` and `_describe_session`) |

### The child → wrapper summary contract

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 246 | **Transcoder dry runs reported themselves as real runs.** `cmd_transcode` and `cmd_convert` returned before `record_summary()`, so `emit_summary_json` printed the untouched module default: `dry_run: false, ok: 0, log: ""`. The manifest recap showed the simulation as a finished run with a row of zeros and never printed its `[DRY RUN]` banner. `cmd_auto` set the flag but still reported 0 planned outputs | transcoder | ✅ FIXED (all three dry-run paths record the PLANNED count with `dry_run=True`, matching the encoder and decoder) |
| 247 | **A child that found no files emitted no summary at all (decoder) or a blank one (transcoder).** The recap then printed `(no summary - ok)` in RED, whose documented meaning is "the child crashed, was killed, or never launched" — an empty or mistyped Source folder was reported as a crash, and the transcoder's `log: ""` also dropped that entry from the "Child logs" list | decoder, transcoder | ✅ FIXED (all four "no input files" paths report an honest zeroed summary with the log path) |

### Wrong information on screen

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 248 | **The Auto Mode report promised folder names no script creates.** `FolderAnalyzer.format_report`'s `mode_names` carried literal, never-formatted `{dest}` placeholders (`"Subfolder (converted_{dest})"`, `"Recursive subfolders ({dest}_files)"`), and `_recommend` printed `creates 'jxl_files' subfolder` where the real folder is `JXL_16bits`. Same class as #161/#169, which fixed the wizard tables and missed the analyzer | wrapper | ✅ FIXED (both go through `_dest_folder_names`, the helper #161 created for exactly this) |
| 249 | **The multi-page help announced the wrong default, and the plain-text branch fell back to it.** Both branches printed `ignore = encode page 0 only, drop the rest (default)` — the default has been `split` since v1.8.2, and `mp_default` two lines below says so. Worse, the non-`rich` branch resolved an unrecognised answer to `"ignore"`, so a typo silently selected the one mode that discards image data: on the real film scans that drops the `SubfileType=4` IR page of every file. (The `rich` branch cannot reach it — it uses `choices=`.) | wrapper | ✅ FIXED (help lists `split` first and marks it the default; both plain-text fallbacks resolve to the DEFAULT, not to a fixed value) |
| 250 | Mode 8 was labelled `DELETE originals` in the Step-7 summary even with `delete_source` off. Mode 8 is in-place recursive; the deletion is a separate opt-in already shown as `DELETE SOURCE: ON (!)` right below | wrapper | ✅ FIXED (`In-place recursive`) |

### Polish

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 251 | **The transcoder validated neither `--distance` nor `--quality`.** `--distance 99` and `--quality 500` sailed through argparse and failed inside cjxl/djxl once per file, with the real cause named nowhere; the encoder has rejected out-of-range distances up front all along. The transcoder also lacked the encoder's "cjxl clamps every lossy distance below 0.05" warning, although the wrapper feeds it `--distance` on the `convert_lossy` workflow | transcoder | ✅ FIXED (both ranges checked in `main()`, exit 2 = invalid arguments; `_warn_distance_clamp` called after `setup_logger()` in `cmd_convert`/`cmd_auto`, per #238) |
| — | Docs: the README's space-estimate bullet read as a toolkit-wide feature; only `jxl_tiff_encoder.py` has a preflight | docs | ✅ FIXED (scoped to TIFF → JXL) |

---

## Round-23 audit — post-v1.9.1 (2026-08-05)

Four-script audit with the codec paths exercised against the real fixtures
(Capture One 16-bit exports, and the 738 MB RGB+IR film scans whose IR page is a
separate `SubfileType=4` page). 32 new regression tests
(`tests/test_audit_round23.py`) plus 9 call-site parity tests; full suite went
546 → 587. Every fix was proven against the pre-fix code first.

The core codec paths came out clean: lossless TIFF→JXL→TIFF is pixel-identical
for RGB, grayscale, gray+alpha, RGBA and 8-bit sources, and lossy `d=0.1` shows
no brightness bias on the big scanner profiles (the "cautious" ICC strategy
correctly skips the 217 KB SilverFast profile). The bugs were all in the
surrounding policy: which runs are refused, what a dry run is allowed to touch,
and what reaches the log.

### Data-safety

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 234 | **The manifest collision guard skipped the modes that actually collide.** #233 narrowed the scan to modes 2/4/5 on the premise that "modes 0/1/3/6/7/8 write only inside each Source's own tree" — false twice: mode 0 HONORS the Destination column, and modes 6/7 write to `<marker>/16B_JXL`, a **sibling** of the Source shared by every entry under the same marker. Two sibling sources under one `_EXPORT` (`TIFF16` + `AdobeRGB`, which do NOT overlap, so the overlap guard stays quiet) produced ONE output: the second entry logged `SKIP (sync: JXL up to date)` and the run exited 0. Reproduced end-to-end | wrapper | ✅ FIXED (`_manifest_needs_collision_scan`: mode 0 scanned unless Destination == Source; modes 6/7 scanned when two entries share a marker dir, or when the marker sits below the Source; 1/3/8 still skipped, and the cheap path is preserved for the auto-generated one-entry-per-export-folder shape) |
| 235 | **`--clean-staging` deleted files during `--dry-run`.** The sweep ran at argument-parsing time, before the dry-run gate, in all three children. A simulation silently removed the failed outputs the KEEP path had preserved for inspection | all 3 | ✅ FIXED (sweep moved into the real-run path, with an explicit "skipped (dry run)" line; the transcoder's stale `checksums.md5` deletion is gated the same way) |

### Consistency across the duplicated helpers (fixed in ALL copies)

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 236 | **The transcoder's documented `TEMP2_DIR` setting was dead code.** All three `cmd_*` did `TEMP2_DIR = args.staging` unconditionally, wiping the script-level setting whenever `--staging` was absent — while `docs/README_jxl_jpeg_transcoder.md` tells users to edit it ("Set `TEMP2_DIR` to SSD when source is on HDD"). The encoder and decoder assign conditionally; this is the #217 fix that never reached the third copy | transcoder | ✅ FIXED (`_apply_staging_args`: `--staging` overrides, its absence does not erase; `_report_staging_leftovers` also reports the effective dir) |
| 237 | The helper-parity test compared helper BODIES only, so three byte-identical copies of `_clean_staging` hid two call-site drifts (#235, #236) | tests | ✅ FIXED (AST call-site checks: the sweep must take `TEMP2_DIR`, must be dry-run gated, and leftovers must be reported for the effective dir — these 9 tests fail on the pre-fix tree in exactly the 5 places that had drifted) |

### Visibility

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 238 | **Messages emitted before `setup_logger()` were lost.** The module logger has no handler at that point: `logger.info` was dropped outright (the entire `--clean-staging` sweep report — files vanished with no line anywhere) and `logger.warning` fell through to `logging.lastResort`, printing unformatted on stderr and never reaching the log file (the `--distance` clamp warning) | all 3 | ✅ FIXED (both moved after `setup_logger()`) |
| 239 | **A manifest kept launching entries after a child exited 2.** Exit 2 means "the output volume filled, nothing was deleted, retry later" — the whole point of the v1.9.0 abort. The wrapper folded it into the generic failure branch and launched every remaining entry against the same full disk, restoring the grinding the abort had removed | wrapper | ✅ FIXED (rc 2 stops the loop, reports how many entries were not started, and lists them as `not started` in the recap) |

### Fidelity and polish

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 240 | **`SubfileType=4` (MASK) was downgraded to 2 on decode.** Film scanners tag the IR/transparency page 4; `tifffile` rejects the value on its `subfiletype=` parameter, so the decoder mapped it to 2 (PAGE) and every round trip silently demoted the IR page to an ordinary extra page. Confirmed on the real `raw_scan`/`raw_scan_2` files | decoder | ✅ FIXED (`_page_subfiletype_kwargs` writes the raw tag 254 via `extratags` for values tifffile refuses; the real 738 MB 3-page scan now round-trips `0/1/4` exactly) |
| 241 | Three smaller ones: `should_process()` could raise `OSError` on a TOCTOU **outside** the worker's try block (bare "error", no message) where the encoder/decoder handle it; `_preflight_space` dropped the destination estimate whenever the output folder did not exist yet — i.e. on the first run, when it matters most; and mode 1 accepted an output positional it silently ignores | transcoder, encoder, decoder | ✅ FIXED (TOCTOU treated as stale; preflight walks up to the nearest existing ancestor, same volume; mode 1 warns that the folder is ignored) |

---

## v1.9.0_beta2 — Full-repo audit (2026-08-01)

*Renumbered on 2026-10-07: the first row was numbered #209, a number the [v1.8.1 audit](#v181--the-audit-release-2026-07) section already used; it is now #495. The rest of this section kept its numbers.*

A fresh four-script audit (wrapper last), every finding reproduced against the
pre-fix code before the fix was accepted. 47 new regression tests
(`tests/test_audit_priority1-4.py`); full suite went 490 → 537. Two of the
audit's suspected bugs were **proven false positives with real files** and are
listed as such at the bottom.

### Critical / data-safety

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 495 | **Mode-8 delete gate certified a file the run did not deliver.** With staging + overwrite of a pre-existing output, a FAILED `shutil.move` (locked destination, ACL) left the stale old file at the final path: it passed `exists()` + integrity, and the source was deleted while the fresh, verified output sat in staging under a UUID name. Same hole in all three children (decoder JXL→TIFF, encoder TIFF→JXL, both transcoder transcode and convert gates) | all 3 | ✅ FIXED (each group tracks which finals actually left staging — `moved_finals` — and the delete gate requires membership; `process_group_convert` now returns `(results, moved_finals)`) |
| 210 | **`--delete-s` bypassed every wrapper gate.** The children run argparse with `allow_abbrev=True`, so any unambiguous prefix of `--delete-source` deletes — but `_flags_request_delete` only matched the full spelling. A preset storing `--delete-s --delete-c` passed the unattended gate and deleted originals from Task Scheduler with no confirmation anywhere — the exact scenario the gate exists to prevent | wrapper | ✅ FIXED (any unambiguous prefix of either spelling is detected; ambiguous prefixes like `--delete` / `--delete-c` alone are left to argparse's own rejection) |

### Silent wrong behavior

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 211 | Auto mode with `--bit-depth 16` and no `--format` produced **8-bit PNGs via the wrong pipeline**: the JPEG+16-bit→PNG pre-switch tested `args.format == "jpeg"`, which is `None` (default JPEG) in `cmd_auto` and `"jpg"` under the alias — pairs were built as `.png` but the worker got `fmt="jpeg"` and ran djxl's JPEG branch without `--bits_per_sample=16` | transcoder | ✅ FIXED (switch evaluates the effective format in `cmd_auto` and `cmd_convert`) |
| 212 | The manifest cross-entry collision guard only scanned each Source's **direct children**, but mode 2 is recursive-flat: `A\deep\foto.tif` (entry 1) and `B\foto.tif` (entry 2) sharing a Destination both become `<dest>\foto.jxl`, invisible to the wrapper and to any child (separate processes) | wrapper | ✅ FIXED (mode 2 scans recursively) |
| 213 | An **empty Destination cell** (the README's recommended format for modes 1/3/4/5/6/7) falls back to Source at load time, which bucketed every entry separately and disabled the guard exactly for the mode-5 collapse (`sub1\foto.tif` + `sub2\foto.tif` → `<root>\JXL_16bits\foto.jxl`) it was built to catch | wrapper | ✅ FIXED (the guard now resolves each file's output with the child script's OWN resolver — lazy import, honoring user-edited folder constants — and skips files the child would skip: outside the export marker, decoder-output folders) |
| 214 | Duplicate or **nested Source folders** re-processed the same files as two child processes writing the same outputs on sync-mtime luck; the collision guard deliberately ignores a file compared with itself, so it could not see this | wrapper | ✅ FIXED (manifest refused up front; `2024` vs `2024_final` is correctly NOT flagged) |

### Consistency across the duplicated helpers (fixed in ALL copies)

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 215 | `_replace_suffix_token` gave up when the FIRST regex match failed the left-boundary test: `MyTIFF_TIFF` → `MyTIFF_TIFF_JXL` instead of `MyTIFF_JXL` | all 4 | ✅ FIXED (`finditer`, first token-valid match; the four copies are logically identical for the first time, so the helper left `PINNED_VARIANTS` and is covered by the parity agreement test) |
| 216 | `_marker_matches`' `endswith` had no left anchor: a custom `EXPORT_MARKER = "EXPORT"` matched a folder named `ReExport` (the default `_EXPORT` was safe — its own underscore anchors it) | all 4 | ✅ FIXED (endswith requires a token boundary or the marker's own leading anchor) |
| 217 | `--clean-staging` only ran when `--staging` was ALSO passed — with staging from the script setting (the documented way) the flag was silently inert | encoder, decoder | ✅ FIXED (cleans the effective staging dir; warns when none is configured) |
| 218 | The libjxl version-floor comparison accepted 0.11.0/0.11.1 while the warning text and README name 0.11.2 | encoder, decoder | ✅ FIXED |

### Polish (manifest parsing, naming, logs, docs)

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 219 | A fractional Mode cell (`7.5`) was silently truncated to mode 7 by `int(float())` | wrapper | ✅ FIXED (refused like any other invalid value) |
| 220 | `_parse_child_summary` raised `ValueError` on a wrong-typed field, killing a finished manifest run at the summary block | wrapper | ✅ FIXED (wrong types degrade to 0) |
| 221 | A manifest with mode-8 rows never got `--delete-source` from the wizard — "DELETE originals" was silently not honored, and the user was never asked | wrapper | ✅ FIXED (the wizard asks and marks `delete_source`; declining keeps sources, said out loud) |
| 222 | Expert-flag deletion charged the wrapper's HHMM token but left the child's OWN confirmation active — a second, invisible prompt mid-stream | wrapper | ✅ FIXED (`--delete-confirm-off` appended after the flags when the wrapper gates) |
| 223 | Comment rows could poison the Direction guard; a folder literally named `source` was eaten as the CSV header; stem comparison was unconditionally lowercased (false collisions on case-sensitive filesystems) | wrapper | ✅ FIXED (header requires a real column name; stems use `normcase`) |
| 224 | Non-rich repeat panel showed `Quality` for distance-driven JPEG→JXL-lossy (the rich panel showed `Distance`) | wrapper | ✅ FIXED |
| 225 | Decoder run header logged `Overwrite: no` when `OVERWRITE = True` came from the script setting | decoder | ✅ FIXED |
| 226 | A marked 2-page group (1 real page at idx≥1 + 1 thumbnail) decoded with `--thumbnail-handling ignore` kept the `_page<N>` suffix — `scan_page1.tif` instead of `scan.tif`, breaking round-trip naming (standalone third-party `_pageN` files were and are untouched) | decoder | ✅ FIXED (`_group_naming_path` takes the pre-filter group size) |
| 227 | Without imagecodecs, `--depth 8` decoded fine, then EVERY output failed the integrity check (which cannot read the JPEG preview page back) and was deleted as a partial — with a message blaming the TIFF | decoder | ✅ FIXED (up-front warning naming the package and `--no-preview`) |
| 228 | The staging sweep logged `KEEP in staging (md5_fail)` for a file the worker had already deleted | transcoder | ✅ FIXED |
| 229 | Docs drift: `--output-suffix` default, `reconvert=` log labels, "jxl_photo.py does not write a log" (it writes combined manifest logs), a decoder comment claiming ignored thumbnails are deleted (they are deliberately KEPT) | docs | ✅ FIXED |

### Second-audit regressions (found in the fixes above, fixed before release)

A second external audit reviewed these fixes and found three regressions in the
priority-2 collision-guard rewrite (bugs 212/213), plus one over-strict gate:

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 230 | The guard's skip set was hardcoded and wrong for every direction: the transcoder skips ITS OWN output folders (`recovered_jpeg`/`jpeg_recovered`/`converted`) via `_is_tool_output_path`, the encoder skips decoder-output folders ONLY in modes 6/7 (its other finders are unfiltered), and the decoder and the transcoder's decode direction skip NOTHING (round-trip sources). False positive: a JPEG→JXL manifest over a tree containing `recovered_jpeg/` was refused. False negative: a mode-2 collision over `converted_tiff/` was missed | wrapper | ✅ FIXED (the guard delegates to each child's own skip logic per direction/mode) |
| 231 | The child's resolver ran on directories and sidecars before the `is_file`/suffix filter, spamming mode-4/5 warnings (`Output outside input tree`, missing suffix token) through the wrapper — thousands of lines before the run started | wrapper | ✅ FIXED (filter before resolving; child logger silenced while the guard resolves — the real run emits its own lines) |
| 232 | `_manifest_source_overlaps` was a hard abort, refusing legitimate intentional manifests (`E:\Fotos` in mode 6 + `E:\Fotos\2024_EXPORT` in mode 0 — different outputs, no conflict) | wrapper | ✅ CHANGED (attended: loud warning + confirmation, default No; unattended presets: still refused, fail-closed like the delete gates) |
| 233 | The collision guard **silently rescanned every Source tree** before anything ran: recursive glob + full sort + per-file stat + a resolver call per source file, with zero output — on a multi-year library on an external drive the run looked hung for minutes before the first `Executing:` line | wrapper | ✅ FIXED (guard skipped for per-source output modes 0/1/3/6/7/8 — a cross-entry collision there requires overlapping Sources, which the overlap check already refuses; per-entry `Collision check: scanning …` progress lines when the scan does run, i.e. modes 2/4/5) |

Coverage gap closed with these: the guard's tests now exercise the transcoder
(encode/decode) and decoder directions, not just tiff2jxl.

---

### Proven NOT bugs (with real files)

- **exiftool `-s` parsing in `get_exif_software` / `read_existing_creator_tool`** —
  the audit suspected bare-value output broke both parsers (D50 "auto" never
  firing; the stale-ICC cleanup dead). Proven wrong against real ExifTool + a
  real Capture One TIFF: a single `-s` still prints `Tag : value` (only
  `-s -s -s` prints values only), the parse was correct, and
  `should_apply_d50_patch` already returned `True` on the pre-fix code.
  Locking tests pin the real output format.
- **Real-run summary "omitting" marker skips** — `find_tiffs_mode6/7` filter
  marker-outsiders before planning, so `skipped_by_mode` is unreachable and
  `skipped_files` is always 0: dry-run and real-run summaries already agree.

---

## v1.8.3 — Manifest run reporting (2026-07-27)

*Renumbered on 2026-10-07: these entries were first numbered #207–#208, numbers the [v1.8.1 audit](#v181--the-audit-release-2026-07) section already used. New number = old + 286.*

Found by running a 3-entry manifest over folders holding thousands of files each:
the user starts it, leaves, and comes back hours later to find out whether
anything broke.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 493 | A manifest run reported only `3 OK \| 0 skipped \| 0 errors` — **entries**, not files. Each entry is a separate child with its own log file, so the per-folder totals scrolled away and the only surviving number counted folders. Answering "did any file fail?" meant opening N logs by hand | wrapper | ✅ FIXED (children emit a machine-readable summary under `--summary-json`; the wrapper aggregates it into a per-entry table, a file-level TOTAL, and the list of failed files with their paths) |
| 494 | **Miscounted:** a corrupt or truncated TIFF was reported as `skipped by multipage policy`. `convert_multipage()` returns an empty list both when a policy asked for the file to be dropped (`--multipage-mode skip`, `--thumbnail-mode exclude`) and when the file has no readable pages at all — the caller could not tell them apart, so a damaged file was filed under a policy that never asked for it, and vanished into the `skipped` count | encoder | ✅ FIXED (new `UnreadableTiff`, raised when the analyzer found neither a real page nor a thumbnail; counted, logged and reported in its own bucket) |

**Why "corrupt" is not an error.** A damaged input is not a failed run: exit codes
keep their current meaning (`1` = the process failed on a file), so automation
reading them does not start firing on broken photos. The count gets its own
column and its own section in the summary instead.

**How the split is decided.** No heuristic: a healthy TIFF always has at least one
page, so "the analyzer returned neither a real page nor a thumbnail" is a reliable
signal. In `split_all` it is stronger still — that mode encodes every page there
is, so an empty result can only mean the file has none.

---

## Post-v1.8.1 — Real-batch usability fixes (2026-07-27)

*Renumbered on 2026-10-07: these entries were first numbered #195–#206, numbers the [v1.8.1 audit](#v181--the-audit-release-2026-07) section already used. New number = old + 286.*

Found by running a 4762-file Capture One library through mode 6 — the kind of
scale the synthetic test suite never reproduces.

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 481 | Planning phase opened every TIFF serially with no output at all: on an external drive a large library sat silent for minutes and looked hung | encoder | ✅ FIXED (scan runs on a thread pool capped at 16, logs `Analyzing TIFF pages (N workers)`, progress every ~5%, and the elapsed time; plan order still follows input order) |
| 482 | `--thumbnail-mode exclude` logged one WARNING per file — an export library where every TIFF has a preview page produced thousands of lines and buried the real errors, for a drop the user had explicitly requested | encoder | ✅ FIXED (counted and reported once in the run summary; `--warn-thumbnail-discard` restores the per-file lines) |
| 483 | Thumbnails dropped in `split` mode were counted in `_multipage_ignored`, so the run summary blamed `--multipage-mode ignore` and told the user to "re-run with --multipage-mode split" — which is what they had already done | encoder | ✅ FIXED (separate `_thumbnails_dropped` counter and its own summary line) |
| 484 | Per-file discard warnings were uncapped in `ignore` mode too | encoder | ✅ FIXED (`DISCARD_WARN_LIMIT = 20`, then a suppression notice; totals always in the summary) |
| 485 | `--dry-run` returned before the discard summary, so a dry run never reported dropped pages once the per-file warnings were quieted | encoder | ✅ FIXED (`_log_discard_summary()` called from both exits) |
| 486 | Wizard asked "Thumbnail handling when splitting" after `split_all`, where the encoder ignores the answer | wrapper | ✅ FIXED (question asked only for `split`; both prompts now list what each mode does, and the Step 7 summary states `split_all` always includes thumbnails) |
| 487 | Duplicate-output abort did not explain the cause; nested marker folders (`Untitled Export/Untitled Export/`) collapse onto one destination in modes 6/7 | all 3 | ✅ FIXED (abort prints a hint naming the one-level collapse rule) |
| 488 | **Data loss:** mode 8 + `--delete-source` deleted a multi-page TIFF after encoding page 0 only. Every existing gate passed — the single JXL written *is* valid and complete — so nothing downstream could notice the other pages existed only in the source. Reproduced: 3-real-page TIFF in, 1 JXL out, source unlinked | encoder | ✅ FIXED (planning records which sources lost real pages; the delete gate refuses them: `KEEP source (pages were discarded...)`) |
| 489 | `--multipage-mode` defaulted to `ignore`, i.e. the default silently dropped pages | encoder + wrapper | ✅ CHANGED (default is now `split`; a single-real-page TIFF still yields exactly `photo.jxl`, so ordinary photos are unaffected) |
| 490 | **Throughput:** the thread pool was fed one OUTPUT FOLDER at a time. A folder with fewer files than `--workers` could never fill the pool, and the pool drained at every folder boundary — modes 3/5/6/7 create one output folder per shoot, so a photo library ran at roughly one worker (CPU ~4% with `--workers 12`) | encoder | ✅ FIXED (one pool for the whole run; staging still flushes per folder, fired when that folder's last file lands). Measured on 8 real 45 MP TIFFs, 8 workers: **33s → 10s** when spread over 8 folders (10s in a single folder, 47s fully serial) |
| 491 | Manifest CSV written as UTF-8 **without BOM**: Excel opens it with the system ANSI codepage, so `240419_山羊公園_長瀞岩畳` displayed as 文字化け — and saving from there wrote the broken bytes back | wrapper | ✅ FIXED (written as `utf-8-sig`; readers use `utf-8-sig`, which also strips a BOM that would otherwise land in the first header cell and turn the header into a data row) |
| 492 | A manifest re-saved by Excel in the ANSI codepage crashed the reader with `UnicodeDecodeError` | wrapper | ✅ FIXED (refused with an actionable message). **Deliberately not** decoded with a guessed codepage: a wrong guess yields a plausible path pointing elsewhere, and these paths drive a converter that deletes sources in mode 8. Pure-ASCII manifests are valid UTF-8, so hand-written files are unaffected |

**Thumbnail pages are deliberately NOT covered by fix 488.** A thumbnail is a
reduced-resolution copy of a page that *is* in the output (TIFF `is_reduced` /
`is_subifd`), so `--thumbnail-mode exclude` does not block deletion — it would
block it for every Capture One export, since they all carry a preview. The delete
line says `(embedded thumbnail page not encoded)` instead. Use
`--thumbnail-mode include` when the decoded TIFF must reproduce the original page
structure exactly.

**Not a bug:** the duplicate-output abort itself. Modes 6/7 drop one folder level
under the marker by design, so `X/photo.tif` and `X/X/photo.tif` legitimately map
to the same `X/16B_JXL/photo.jxl`. The guard stopping the run is what prevents a
silent overwrite.

---

## v1.8.1 — The Audit Release (2026-07)

Twelve full audit rounds on the 4 scripts, each verified with reproductions and real-data batteries (Capture One 16-bit exports, 700 MB RGB+IR film scans). All fixes ship with regression tests (174 passing in `tests/`). Only the highest-impact bugs are detailed individually here; the full list is in `docs/RELEASE_v1.8.1.md`.

### Critical / data-safety

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 172 | `--no-verify` + djxl < 0.12: source deleted with a stored-but-never-compared MD5 — no verification at all | transcoder | ✅ FIXED (delete gate requires `md5_verified` from the same run, or djxl ≥ 0.12's `--reconstruct_jpeg`) |
| 173 | Invalid output recorded as OK: `cjxl`/`djxl` returning 0 with an empty/truncated file; smart sync then skipped it forever | all 3 | ✅ FIXED (every successful output passes an integrity check; failures deleted + per-file error) |
| 174 | Bare JXL codestream passed the delete gate on a 2-byte signature | encoder + transcoder | ✅ FIXED (container required; every toolkit output is one) |
| 175 | Partial/corrupt output left at destination on failure, then treated as "up to date" by smart sync | encoder + transcoder | ✅ FIXED (partial deleted on error; pre-existing outputs preserved) |
| 176 | MD5-failed decode output kept at destination and skipped on re-run | transcoder | ✅ FIXED (bad output deleted immediately) |
| 177 | `checksums.md5` recorded coverage for unvalidated outputs | transcoder | ✅ FIXED (written only after integrity passes) |
| 178 | Multipage groups merged across folders (same marker id) — one TIFF with duplicated pages, mode 8 deleted all copies | decoder | ✅ FIXED (group key is `(folder, group-id)`; duplicates demoted to standalone) |
| 179 | Source TIFF named `*_page<N>` / `*_thumbnail` corrupted page order and thumbnail roles on reconstruction | encoder + decoder | ✅ FIXED (authoritative `jxlphoto-page:` / `jxlphoto-thumb` XMP markers; filename is fallback only) |
| 180 | Modes 6/7 crashed with `IndexError` when a *filename* matched the `_EXPORT` marker | all 3 | ✅ FIXED (marker matches directory parts only) |
| 181 | Wizard "JXL → JPEG Auto" also converted folder JPEGs/PNGs *into* JXL (and could delete them in mode 8) | wrapper + transcoder | ✅ FIXED (`--from-jxl` flag) |
| 182 | Wizard "JPEG → JXL lossy" also converted (and in mode 8 deleted) folder PNGs | wrapper + transcoder | ✅ FIXED (`--from-jpeg` flag) |
| 183 | Auto mode encoded before decoding: `photo.jpg` + `photo.jxl` in one folder → JXL source overwritten before decoding | transcoder | ✅ FIXED (decode runs first + output==input abort when a write would happen; reruns are idempotent) |
| 184 | `shutdown`/locked-file `shutil.move` or `unlink()` aborted the whole batch mid-run | all 3 | ✅ FIXED (guarded; kept with warning) |
| 185 | TIFF integrity gate accepted truncated TIFFs (header-only check) | decoder + transcoder | ✅ FIXED (forced read of the last pixel of the last page) |
| 186 | JPEG/PNG integrity gates accepted truncation (SOI/signature only) | transcoder | ✅ FIXED (EOI / IEND required) |
| 187 | Wizard mode 8: double delete confirmation — wrapper HHMM + invisible child prompt → apparent infinite hang | wrapper + all 3 | ✅ FIXED (`--delete-confirm-off`; wrapper confirms once) |
| 188 | Manifest entries with mode 8 deleted without any HHMM gate | wrapper | ✅ FIXED |

### High

| # | Bug | Script | Status |
|---|-----|--------|--------|
| 189 | ICC cautious-cache read-modify-write race across workers (corrupted/lost cache) | encoder | ✅ FIXED (lock + atomic write + cjxl-versioned key) |
| 190 | exiftool calls with raw paths in argv: `[ ]` treated as wildcards, non-ASCII paths broken on Windows | all 3 | ✅ FIXED (UTF-8 argfiles everywhere, `FileName=UTF8` + value charset) |
| 191 | Multi-line `dc:Description` injected bogus argfile lines | encoder | ✅ FIXED (newline sanitization) |
| 192 | Wizard passed `--delete-source` without suppressing child prompt; child blocked on stdin forever (timeout was dead code) | wrapper | ✅ FIXED (idle-timeout runner; HHMM in wrapper + confirm-off in child) |
| 193 | Multipage/grayscale XMP marker writes never checked exiftool's return code — silent round-trip corruption | encoder | ✅ FIXED (failure = per-file error) |
| 194 | `--force-transcode` on a `.jxl` routed to *encode* (`djxl file.jxl file.jxl`) | transcoder | ✅ FIXED (routes to jbrd-gated decode) |
| 195 | Auto + `--force-convert --format png` produced 8-bit PNGs on the JXL fallback | transcoder | ✅ FIXED (PNG default 16-bit preserved) |
| 196 | Convert modes 1/3 flattened the tree into one `converted/` folder (cross-folder collisions) | transcoder | ✅ FIXED (per-folder subfolders, aligned with transcode) |
| 197 | `copy_metadata` wiped legitimate user `ImageDescription`/`Software` (substring match on "shape"/"tifffile") | decoder | ✅ FIXED (only tifffile shaped-JSON/defaults cleared) |
| 198 | Delivered JPEG/PNG carried the `ICC:<base64>` CreatorTool blob (incl. the bare-blob common case) | transcoder | ✅ FIXED (stripped; wrong-profile pointer after sRGB conversion eliminated) |
| 199 | Gray+alpha JXLs failed TIFF writing (`expected 3, got 2`) when unmarked; LA preview failed with "cannot write mode LA as JPEG" | decoder | ✅ FIXED (minisblack + extrasample; LA→L preview) |
| 200 | Mode-7 Auto Mode preview promised one subfolder but the run processed all (seed wiped in Step 5) | wrapper | ✅ FIXED (seed preserved; recommendation requires a single origin subfolder) |
| 201 | `--icc-profile`/`--to-srgb` validated but silently inert: decode without ImageMagick delivered unconverted files | transcoder | ✅ FIXED (guard after direction auto-detect; hard failure) |
| 202 | `--to-srgb` used `magick -colorspace` (mathematical reinterpretation, wrong for wide gamut) | transcoder | ✅ FIXED (real sRGB ICC via `-profile`) |
| 203 | Integrity gate rejected (and deleted!) bit-exact JPEGs with trailing data after the EOI (Motion Photos, appended payloads — preserved by jbrd on purpose); MD5 check never ran | transcoder | ✅ FIXED (EOI/IEND searched in the last 64 KB instead of required at EOF) |
| 204 | Without `imagecodecs`, JXL→TIFF decode silently quantized 16-bit RGB/RGBA PNGs to 8-bit (output still "16-bit", data degraded) | decoder + wrapper | ✅ FIXED (hard per-file error for 16-bit RGB/RGBA/LA PNGs without imagecodecs; wrapper shows ✗ + required-for-16-bit message) |
| 205 | Auto Mode → [P] manifest → [Y] on mode 7 lost the auto-detected export subfolder (ran as mode 6; C1 trees aborted on duplicate destination) | wrapper | ✅ FIXED (same propagation as the direct [Y] path) |
| 206 | "Repeat last workflow" silently reapplied `delete_source` and expert flags without showing them | wrapper | ✅ FIXED (Last Workflow Settings table now shows DELETE SOURCE: ON and expert flags) |
| 207 | `.jfif`/`.jpe` outputs refused by the integrity gate (unknown extension) | transcoder | ✅ FIXED (added to the JPEG branch) |
| 208 | Editing workers/quality/effort in "Edit default settings" had no effect on any run: the screen wrote `default_*` while the wizard and "Repeat last workflow" both read `last_*` from the previous session. Read as "the repeat resets my workers" | wrapper | ✅ FIXED (a value changed in settings is also adopted as the `last_*` for the next run; untouched values still keep what the last run used, and the screen flags a default the saved session is overriding) |
| 209 | Manifest runs (mode 99) were never saved, so they could not be repeated and a recurring sync meant redoing the whole wizard | wrapper | ✅ FIXED (the CSV path is persisted and the repeat re-reads the file, picking up Excel edits; the `Direction` and path-traversal guards were extracted so the repeat validates exactly like the wizard) |

### Medium (selection)

- Exit codes (`0/1/2/3`) implemented across all scripts; wrapper distinguishes safety-abort from failure and cancelled.
- exiftool timeouts on big files (10 s) raised to 60–180 s; djxl timeouts 120 → 600 s.
- Worker exceptions can no longer kill a batch in any script (futures guarded; TOCTOU `stat()` guarded).
- Mode 4 folder rename: case-insensitive, first-token-only, `name_DEST` fallback; wrapper preview matches.
- `_marker_matches`: token boundaries (`exports`/`EXPORTED_RAWS`/`reexport` rejected; `Export_Lightroom`/`Lightroom_Export` accepted).
- Orientation tag round-trips (pipeline never rotates pixels).
- Duplicate-output abort is case-insensitive and lists conflicting source files.
- Finder filters: JPEG/PNG scans skip only toolkit decode-output folders *relative to scan root*; encoder modes 6/7 skip decoder output folders; JXL scans unfiltered (no round-trip breakage).
- `reorder_jxl_boxes`: `brob`/`jbrd` moved before codestream; size-0 box header rewritten when regrouped; raises on truncated extended boxes.
- `--delete-source` confirmations never fire on dry runs; dry runs never create folders or require cjxl.
- Palette/CMYK/planar-separate/spp∉{1,3,4} TIFFs rejected early with a rejected-files log.
- Grayscale detection driven by the actual array, not TIFF metadata.
- `_verify_jxl_integrity`/`_verify_file_integrity` walk the full box chain and require a codestream box.
- `read_png_to_numpy`: imagecodecs shape errors are hard per-file errors (no silent 16→8-bit degrade); LA PNGs preserved.
- `extract_trc_from_icc`: gamma read at the correct ICC offset (+12) for parametric curve types 1/2.
- `--output-suffix` revived in convert mode 2 (explicit output vs suffix folder).
- `extract_icc_native`: `-o` placed before the input file (exiftool is order-sensitive).
- Repeat-last: HHMM re-asked for mode 8; mode-2 output dir only reused for the same input folder; no live-config mutation; JXL→JPEG defaults to auto (jbrd-safe).
- Wrapper: idle-timeout child runner, Ctrl+C kills child, markup escaped, cp1252-safe stdout, quoted pasted paths, clamps in both UIs, Step-7 shows mode config + DELETE flag, mode-7 subfolder asked in Step 5.
- Manifest: `Direction` guard column, picker, Excel `7.0` mode parsing, header-row detection, `..` path-part check, Destination-ignored warning, dry-run forwarded to children.
- Stale `jxlphoto-*` relation markers cleaned on re-encode; stale ICC blob removed from existing CreatorTool.
- JPEG preview rewrite no longer injects tifffile default tags; previews never upscale.
- `read_ppm_to_numpy` accepts single-line PNM headers and validates truncation.
- TRC/gamma offsets, D50 dedup stats, uppercase extension finders, `--container=1` lossy-only.
- Test-suite hygiene: tests no longer depend on exiftool/rich/root semantics (fixtures + `skipif`).
- 18th round hygiene: `default_depth` initialized on all paths (no latent `UnboundLocalError`); ICC sniff checks `srgb` before `adobe` (log label); `get_exif_software` cache bounded (1024); 3 tests skip cleanly without imagecodecs (`importorskip`).

← [JXL Photo](../../README.md) · [All pages](../README.md) · [For developers](README.md)

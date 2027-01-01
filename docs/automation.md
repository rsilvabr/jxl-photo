# Running without anyone watching, and from other programs

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

*This page is about the menu and the scripts. Using the window? [Find by task](README.md#i-want-to) leads to its pages.*

Everything here is for a run that nobody starts by hand: a scheduled task that keeps a library in sync, a batch file with several presets, or another program that calls the scripts and reads what they print. A run started from the menu is in [the wizard's page](README_jxl_tools.md).

**On this page:** [Run a preset](#run-a-preset-without-the-menu) · [Schedule it](#scheduling-on-windows) · [Several presets](#several-presets-in-one-run) · [Keep the window open](#keep-the-window-open) · [Exit codes](#exit-codes) · [Logs](#logs) · [Subcommands](#scripts-as-subcommands) · [Environment variables](#environment-variables) · [Summary](#summary-for-programs) · [Originals set aside](#the-folder-jxl-photo-set-aside) · [Setup](#the-setup-for-programs) · [Serve mode](#serve-mode)

## Run a preset without the menu

A preset is a saved job: save the last one with `[s]` on its review screen, or from the Presets menu (menu 3). Run it later with no menu and no questions:

```powershell
py jxl_photo.py --list-presets                     # names, and what each one does
py jxl_photo.py --run-preset "NIGHTLY SYNC"        # runs it and exits
py jxl_photo.py --run-preset "NIGHTLY SYNC" --dry-run
py jxl_photo.py --run-preset "NIGHTLY SYNC" --overwrite
```

Quote a name that holds spaces. The name is the one in the list, written the same way.

| | |
|---|---|
| Default | Sync: only what is newer than its output is converted again. `--overwrite` redoes everything |
| `--dry-run` | Off unless you type it. It is never taken from the stored job: a saved simulation does not turn the scheduled job into a simulation, nor the other way round |
| `--overwrite`, `--dry-run` | Refused (exit 2) without `--run-preset`: a stray `--dry-run` that did nothing would be a real conversion for someone who asked for a simulation |
| Exit code | `0` it ran with no failure, `1` something failed (cjxl and djxl both missing included, or a script missing), `2` refused before anything was started: no preset has that name (the names that exist are printed), the command line is wrong, or the preset cannot run (options that cannot run together, a preset that deletes or replaces, its folder or manifest gone, a corrupt preset; the reason is printed) |

`--list-presets` reads only; it works with no codecs installed, which helps to check what a settings file carries before copying it to another machine. The other wizard flags are `--version` (print `jxl-photo X.Y.Z` and exit) and `--recheck` (look for cjxl, djxl, ExifTool and ImageMagick again and refresh the menu's status line; use it after installing or moving a tool). At start the wizard warns, without stopping, when a script in its folder is from another release than the wizard itself.

**A preset that deletes or replaces cannot run unattended**, in any mode. A preset with `delete_source` on, with `--delete-source` in its expert flags, with `DELETE_SOURCE = True` in the script, or one that recompresses JXLs in place (mode 0 or 8, or a mode 2 output folder inside the input that already holds JXLs) is refused with an explanation (exit 2, nothing started): the confirmation is a typed token, and honouring it automatically would let a scheduled task delete originals on its own. Run it from the menu, or add `--dry-run` to simulate it. The same holds for a preset that moves originals (`advanced.move_originals`, the *Imperfect photos* row's `[m]`): a move needs the delete, so it never runs unattended; the key alone, without a delete, moves nothing, and a preset saved before v2.31.2 has no such key and copies. [The confirmation](guide_delete_safely.md#the-confirmation), [in a manifest or a scheduled run](guide_delete_safely.md#in-a-manifest-or-a-scheduled-run).

**A folder list as a preset.** Make the manifest CSV, prove it once from menu 4 (a dry run first if you like), then save that run as a preset. The preset keeps the path of the CSV, not a copy of its rows, so the scheduled job follows your edits. One manifest holds one direction (TIFF to JXL, JXL to JXL, JPEG to JXL, never mixed); a library with several workflows has one preset per manifest, run together by [a batch file](#several-presets-in-one-run). [The manifest](README_manifest.md).

**A stuck script is stopped.** The wizard stops a script that prints nothing for `child_idle_timeout_minutes` (default: `60`, at least `5`; set in the wizard's configuration file only): [the wizard's own settings](settings.md#the-wizards-own-settings).

## Scheduling on Windows

One line works the same in `cmd` and in PowerShell (a `^` continuation does not work in PowerShell, and a long line pasted from a narrow window can arrive broken in two, so keep it on one line):

```text
schtasks /Create /TN "jxl-photo nightly" /SC DAILY /ST 03:00 /RL LIMITED /TR "cmd /k cd /d C:\tools\jxl-photo && py jxl_photo.py --run-preset "NIGHTLY SYNC""
```

Nested quotes in `/TR` are fiddly: keep the preset name free of spaces, or put the command in a `.cmd` file (next section) and give `/TR` only the file. In the task editor (*Create Task, Actions, New, Start a program*) the same task is:

- **Program/script:** `cmd`
- **Add arguments:** `/k py jxl_photo.py --run-preset "NIGHTLY SYNC"`
- **Start in:** the folder where `jxl_photo.py` lives. **Do not leave it blank.** `py jxl_photo.py` is looked up there, and a blank field starts the task in `C:\Windows\System32`, so every run fails at once with `can't open file ... jxl_photo.py` and exit code 2, the same code as "no such preset". The logs themselves always land in `Logs\` next to the scripts.

Before you rely on a task:

- **Test it the way the task runs.** The task starts with its own environment, not the shell you tried the command in: `py`, `cjxl`, `djxl`, `exiftool` and (for copies) `magick` must be found on the PATH of the account that runs it. [Install](install.md) says how to check; `py jxl_photo.py setup --check` reports what is wrong and writes nothing.
- **A mapped drive letter (`Z:`) exists only in the session that mapped it.** A task set to run whether you are logged on or not does not see it; give the preset the drive's UNC path (`\\server\photos`) instead.
- **A folder that grows, mirrored elsewhere:** a mode 2 preset with *Keep the subfolders*, or a folder list with the [`KeepFolders`](README_manifest.md#keepfolders--the-subfolders-stay-mode-2) column, writes each night's new photos into the same subfolders of another place. On a command line: `--mode 2 --keep-folders` ([what it does](modes.md#keeping-the-subfolders-in-mode-2)).
- **A drive that is not there is a failure, not a skip.** A source folder that is missing ends the run with an error and a non-zero exit code, which the window or the batch file's `echo` line shows.

Leave "random delay" off in the trigger: with *Delay task for up to 1 day* a run can start any time in the 24 hours after the time you set.

### Run it now

To test a new task, or to catch up after a night it skipped, start the task itself: it runs what the schedule would, with the same program, folder and window.

```text
schtasks /Run /TN "jxl-photo nightly"
```

From Task Scheduler: right-click the task, *Run*. `SUCCESS: Attempted to run` only means the task was started; the result is in the window it opens and in the logs. Close the window of the previous run first: while it is open the task counts as *Running*, and Task Scheduler ignores the new start (`schtasks /Query /TN "jxl-photo nightly"` shows `Running` or `Ready`). To watch a run live, start it in a terminal yourself: `cd /d C:\tools\jxl-photo`, then the command, with `--dry-run` added to see what it would convert.

## Several presets in one run

One scheduled task can run any number of presets, in order, from a batch file. That keeps a library with several workflows in sync with one task: the TIFF masters, then light copies made from those masters (they must run after the masters of the same night), then a JPEG folder. Save this as `run_scheduled_presets.cmd` in the folder where `jxl_photo.py` lives:

```bat
@echo off
rem One block per preset, in the order they must run.
cd /d "%~dp0"

echo === %date% %time%  NIGHTLY SYNC
py jxl_photo.py --run-preset "NIGHTLY SYNC"
echo === exit code %errorlevel%

echo === %date% %time%  PHONE COPIES
py jxl_photo.py --run-preset "PHONE COPIES"
echo === exit code %errorlevel%

rem py jxl_photo.py --run-preset "JPEG FOLDER"
echo === %date% %time%  done
```

- **The `echo` lines are the morning report.** With the window kept open, each preset ends in one line (`0` ran, `1` something failed, `2` refused before anything was started: no such preset, or a preset that cannot run), so the bottom of the window says whether to scroll up.
- **Order matters** when one preset reads what another writes: masters first, derivatives after.
- **Each line runs even if the one before failed.** Every preset is its own run with its own log, so one bad folder does not cancel the others. Join lines with `&&` only if a failure must stop everything after it.
- **`rem` switches a line off** without deleting it.
- `cd /d "%~dp0"` makes the file work from wherever it is started, so the task needs no *Start in*.
- Do not list presets that delete or replace: they are refused unattended and only clutter the log.

Then point one task at the file (every Saturday at 23:30 here; `/SC DAILY` for every night):

```text
schtasks /Create /TN "jxl-photo" /SC WEEKLY /D SAT /ST 23:30 /RL LIMITED /TR "cmd /k C:\tools\jxl-photo\run_scheduled_presets.cmd"
```

A task that exists already: `schtasks /Change /TN "jxl-photo" /TR "cmd /k C:\tools\jxl-photo\run_scheduled_presets.cmd"` replaces what it runs and keeps the schedule. If it asks for the *run as* password, press Enter: the task stays "run only when logged on". *Access denied* means an administrator created the task: run the console as administrator. Keep the path free of spaces, or the quoting inside `/TR` gets fiddly.

## Keep the window open

A scheduled run has nobody watching it. With `cmd /c`, or with *Program* `py` in the task editor, the window closes the moment the run ends, **including when it failed**. Everything is still in `Logs\`, but nobody opens the logs after every run: a preset that starts failing one night (a moved or unplugged drive, a full disk, a safety abort, a batch of out-of-memory errors) keeps failing quietly until you look for a file that was never written.

So every example here uses `cmd /k`: the window stays open after the run with the summary and every error on screen, and the next morning that window is the report. To switch an existing task over, `schtasks /Change /TN "<task name>" /TR "cmd /k ..."` changes only what it runs; in the task editor use *Actions, Edit*, **Program/script** `cmd`, **Add arguments** `/k ` followed by what it ran before.

Three things to know:

- **The window appears only when the task runs as you, while you are logged on** (*General, Run only when user is logged on*, what `schtasks /Create` without `/RU` sets up). A task set to *Run whether user is logged on or not* runs in a hidden session and shows no window, whatever `/k` says. On the nights it runs, lock the screen instead of signing out.
- **Close the window once you have read it.** While it is open the task counts as *Running*, and Task Scheduler's default (*Do not start a new instance*) skips the next run. That is a safeguard as much as a catch: a failure nobody has looked at holds the next run back instead of piling up behind it. *Stop the task if it runs longer than 3 days* closes a forgotten window in the end.
- **`/c` is for a machine nobody reads**, such as a server or an account nobody logs on to. Then read the exit code in Task Scheduler's *History* (`0x1` is a failure, a refusal or an abort) and [the logs](#logs).

## Exit codes

One table for the four scripts. A dry run that meets no usage error ends `0`, and that does not promise the exit code of the real run: a decode that would refuse to overwrite an original TIFF says `would REFUSE` and still ends `0`.

| Code | Meaning |
|---|---|
| `0` | Done, no errors. A skipped file is not an error |
| `1` | One or more files failed, or a required tool is missing, or a file was refused because its output's name holds [another photo](behavior_and_limitations.md#another-photo-of-the-same-name) (said at every run until one of the two is moved). In modes 6 and 7 also when no file failed, but [a link](modes.md#modes-6-and-7) that nobody has answered leads out of the input folder with photos behind it, the results of photos would lie behind a link, or the place of a link can't be told; the last lines name the links. In the encoder a TIFF with no readable page is a failure too (it is listed under `Corrupt:` and in the summary's `unreadable_files`). The recompressor also ends `1` when its delete gate refused the whole run |
| `2` | The run was refused or gave up: an option the script rejects (`--workers 0`, `--distance 99`, a `--mode` that is not 0 to 8), two files on one output, an output folder inside the input, a delete with the overwrite guard off, a temp folder with a `%` in its path or a `TMP` of 261 characters or more, a [chosen program](install.md#which-programs-jxl-photo-runs) that is gone or does not run, a disk that filled up. It outranks `1`: a run that gave up early is not a run that finished with some bad files, and the first is worth trying again |
| `3` | The delete confirmation was not given: declined, or no input to read it from (a script started with no terminal and `--delete-source` is cancelled, not deleted). Nothing was deleted |
| `130` | Ctrl+C. No file started after it, the files in progress finished, nothing was deleted after it, the summary was printed. A second Ctrl+C stops at once. Ctrl+Break or closing the window stops everything at once |

Things that differ by script:

- A missing input path ends `2` in all four scripts.
- The transcoder's `--repair-jbrd` ends `1` when an archive is still broken, rebuilds another JPEG or cannot be read; the recompressor's `--refresh-explorer-thumbnails` ends `1` when a file failed.
- The wizard ends `130` on Ctrl+C in a menu; `jxl_photo.py setup --check` ends `1` on an error it found, and writes nothing.
- `jxl_photo.py list --json`, by which jxl-photo's window makes folder lists, ends `0` when its input ends, `2` on a wrong command line and `1` when nobody reads its answers any more. Whether a list was saved stands in each answer, never in the exit code. It is made for that window, and its form may change with it.
- `jxl_photo.py renamed --json`, by which that window gives folders of JXLs the new name of their event, ends `0` when it is done, `2` when it was refused and nothing changed, and `1` when it failed or could not put everything back. It is made for that window, and its form may change with it.

A source kept by a delete gate (a `KEEP` line, including `Metadata left out`) is not an error: the run still ends `0`. An unexpected metadata difference is the file's `ERROR`, and the run ends `1`.

A program reads the code like any other:

```powershell
py jxl_photo.py encode "D:\Photos\2025 京都 嵐山 [final]" --mode 7 --summary-json
if ($LASTEXITCODE -eq 2) { "refused or gave up: fix the command or the disk, then run it again" }
elseif ($LASTEXITCODE -ne 0) { "some files failed: see Errors (N) in the log" }
```

A run that had errors names the failed files once more at its end (`Errors (N):`, the first ten, at WARNING level), for whoever reads only the last lines of a window or a log. With `--summary-json` it does not: the program that reads the summary has the list.

The codecs do not receive the Ctrl+C: each tool is started in a group of its own, so the files in progress really finish.

**`--delete-confirm-off`** (`DELETE_CONFIRM` is the setting) removes the typed question before a delete or an in-place replacement, and nothing else: every check before a delete still runs. The wizard passes it after charging its own `HHMM` token; a program that calls a script with `--delete-source` after asking its own user does the same. A scheduled run should not delete at all: that is why a preset that deletes is refused, and why a serve process refuses the flag. [The confirmation](guide_delete_safely.md#the-confirmation).

## Logs

Every script writes its own log, one file per run:

```
<script folder>\Logs\<script>\YYYYMMDD_HHMMSS_<pid>.log          e.g. Logs\jxl_tiff_encoder\20261201_030000_4172.log
```

- The file holds the lines the window shows (`HH:MM:SS | INFO | ...`) plus the `DEBUG` ones (why a delete gate kept a file, which profile was used, why a stamp was skipped); the window shows `INFO` and above.
- The first lines name the version and the script (`jxl-photo 2.31.3 | jxl_tiff_encoder.py`), the settings file and the settings it changed (`Script settings overlay: <file>: N value(s): ...`, [how it is chosen](settings.md#three-ways-to-change-a-setting)), the log's own path, and one line with the settings the run uses (mode, distance, effort, workers, whether it deletes).
- Each file logs one line (`[n/total] OK | photo.tif -> D:\Archive\photo.jxl`, or `OVERWRITE`, `SKIP (...)`, `ERROR`), and the run ends with `Done: N OK | ... | N errors` and the `Log` line again. When it applies, the run also prints: `Metadata: N file(s) with something left out, M with an unexpected difference` (a WARNING, said only when one of the numbers is not zero) and `N file(s) carry no integrity record (written before 2.31.1, or by another program): their picture data could not be checked` (INFO).
- `rejected_files.log` in the same folder lists, one line each with the reason, the files a script refused to convert (a TIFF type it does not support, a refused overwrite, a `--force-transcode` JXL with no JPEG inside).
- **The wizard** streams the script's output and writes a log of its own for a **manifest run**, a combined summary of every row, and for a preset of one folder started with `--run-preset`, the same summary with one row: `Logs\jxl_photo\YYYYMMDD_HHMMSS_<pid>.log`, with the full failure list and the log of each row.
- **A serve process** keeps one log for all its jobs, and a job's lines are written before its answer ([serve mode](#serve-mode)).

`JXLPHOTO_LOG_DIR` moves all of these elsewhere ([environment variables](#environment-variables)). A folder name with Japanese characters, `[ ]` or a `%` is written to the log in UTF-8 as it is.

## Scripts as subcommands

`jxl_photo.py` runs any of the four scripts as the main program, with the arguments you give:

| Command | Runs |
|---|---|
| `jxl_photo.py encode ARGS` | `jxl_tiff_encoder.py ARGS` |
| `jxl_photo.py decode ARGS` | `jxl_tiff_decoder.py ARGS` |
| `jxl_photo.py recompress ARGS` | `jxl_recompressor.py ARGS` |
| `jxl_photo.py transcode ARGS` | `jxl_jpeg_transcoder.py ARGS` |

The call is made before the wizard loads, so there is no menu and no dependency check, and the exit code, the output and Ctrl+C are the script's own. `jxl_photo.py encode -h` lists the script's options, and `jxl_photo.py encode --version` prints `jxl-photo X.Y.Z`. Use these names from a batch file or a program when the program should not care where the scripts sit: the six files (`jxl_photo.py`, the four scripts and `jxl_photo_common.py`) must stay in one folder, all of one release; a script that finds a common module of another version stops with a line that says so. `--serve` and `--summary-json` work through these names the same way.

## Environment variables

| Variable | Effect |
|---|---|
| `JXLPHOTO_LOG_DIR` | Moves every log folder (the wizard's and each script's, with `rejected_files.log`) to this folder instead of `Logs\` next to the scripts. With it set, nothing is written next to the scripts |
| `JXLPHOTO_SETTINGS` | The settings file to read. Set but **empty**: no settings file, every script uses the values written at its top (what a program that must not depend on one person's settings file sets). A path that does not exist changes nothing, and the log says so. Unset: `.jxl_script_settings.json` next to the scripts, then in the user folder: [three ways to change a setting](settings.md#three-ways-to-change-a-setting) |
| `JXLPHOTO_PROGRAMS` | The file that says [which programs jxl-photo runs](install.md#which-programs-jxl-photo-runs), with its whole path. Set but **empty**: no choice, the tools the PATH gives. A path that does not exist stops the run (exit 2). Unset: `.jxl_photo_programs.json` next to the scripts, then in the user folder. `JXLPHOTO_SETTINGS` does not turn it off |
| `JXLPHOTO_JXL_THUMB` | `1` or `0` says whether jxl-thumb is installed as Explorer's `.jxl` handler, in place of looking it up in the registry. It matters when `EXPLORER_THUMBNAIL` is `auto`: a lossy output then gets its Explorer thumbnail only when the handler is there (lossless ones always do). Set `1` for files that will be viewed on another PC that has it |
| `JXLPHOTO_NO_UPDATE_CHECK` | Any non-empty value stops the wizard asking GitHub for a new release (the menu does it at most once a day; a run with `--run-preset` never does) |
| `JXLPHOTO_THUMBNAIL_TIP` | Replaces the text of the wizard's menu tip about Explorer thumbnails; empty turns the tip off |
| `TEMP`, `TMP` | A temp folder with a `%` in its path is refused at the start of every script, before any file is touched (exit 2, the reason on stderr): ExifTool reads `%` in a name as a format code. On Windows a `TMP` of 261 characters or more would hang the first program started, so it is refused too. Set `TEMP_DIR` at the top of a script, or these two variables, to a plain folder |

## Summary for programs

`--summary-json` (in the four scripts) prints one machine-readable line at the end of the run, on standard output, besides the normal lines:

```
##JXLSUM## {"script": "jxl_tiff_decoder", "ok": 1, "overwritten": 0, "skipped": 0, "errors": 0, "dry_run": false, "metadata_left_out": 0, "metadata_unexpected": 0, "extras": {}, "failures": [], "failures_truncated": false, "log": "C:\\Logs\\jxl_tiff_decoder\\20261201_030000_4172.log"}
```

The line starts with `##JXLSUM## ` and the rest is JSON, one line, UTF-8. The wizard reads it to total a folder list. A program may read it the same way: find the line that starts with the prefix.

| Key | Holds |
|---|---|
| `script` | The script's name, without `.py` |
| `ok`, `overwritten`, `skipped`, `errors` | The run's counts. `overwritten` is part of `ok`: the outputs that replaced an existing one. In a dry run it says how many existing outputs the real run would replace at most (fewer when a source turns out damaged or of a kind that is not converted), and the text says it too (`Dry run: 4 of the outputs would REPLACE the one that is there now.`, only when there are any); before v3.0.0 a dry run gave 0. The recompressor's in-place replacements are not in it, in the dry run nor in the real one: a dry run names them in the text and in `extras` (`replaced in place`) |
| `dry_run` | `true`: the counts are "would have", nothing was written |
| `extras` | Counts the script chose to report, by label, only the non-zero ones. The delete counts have fixed labels: `Sources deleted`, `Sources deleted (already archived)`, `Sources KEPT by a delete gate`, `Refused (output belongs to another source)`. `Refused (the output name is another photo's)` counts the files whose output holds [another photo](behavior_and_limitations.md#another-photo-of-the-same-name): not among `errors`, exit code 1, each named in `not_perfect`. Since v3.0.0-beta2 four counts of what was skipped although [the output does not say that it is that file's](behavior_and_limitations.md#whose-file-is-that-before-a-photo-is-skipped), exit code unchanged: `Up to date, the output records another folder`, `Up to date, another folder, and compared: the same photo` (part of the first), `Up to date by name only`, `Up to date, the output's record could not be read` |
| `failures` | `{"file", "reason"}` of the failed files, 200 at most; `failures_truncated` is `true` when there were more |
| `metadata_left_out`, `metadata_unexpected` | All four scripts, since v2.31.1: how many outputs the metadata check reported as leaving something out (their sources were kept, and the run still ends `0` for them) and how many had an unexpected difference. An unexpected difference in an output this run wrote is also one of `errors` (exit `1`); in an existing output judged by `--delete-skipped` it only keeps the source |
| `unreadable`, `unreadable_files` | Encoder and recompressor only: the files that could not be read, apart from the failures |
| `not_perfect` | Since v2.31.2, all four scripts: every source that did not become a perfect output, the errors and the unreadable files included, 200 at most (`not_perfect_truncated` is `true` when there were more). Each entry is `{"file", "class", "reason", "output", "action", "retry"}`; `class` is one of `picture_left_out`, `metadata_left_out`, `metadata_unexpected`, `pixels`, `damaged`, `unsupported`, `environment`, `safety_gate`, `policy`, `not_verified`. [The list](guide_delete_safely.md#the-list-of-imperfect-outputs) |
| `links` | Since v3.0.0-beta2, only in modes 6 and 7 and only when photos stayed out because of [links](modes.md#modes-6-and-7) that nobody has answered: `photos`, how many are known of, and `links`, a list of `[link, where it leads, state, photos]`; the state is `open` (it leads out of the input), `results` (new files would lie behind it), `file` (a link to one photo), or `gone`, `shut` or `mute` (its place can't be told). The same counts are in `extras` as `Not converted, behind links` and `Links that could not be looked into` |
| `originals_moved` | Since v2.31.2, the encoder, only in a run with `--move-originals`: how many sources were deleted once their original was copied into the JXL's folder and checked. Not counted in `Sources deleted` |
| `originals_copied`, `originals_there`, `originals_not_sent`, `originals_removed` | Since v2.31.2, the encoder and the transcoder, only in a run that sends originals (`--on-imperfect`): how many originals were copied, found already there, not sent, and how many earlier copies were removed; `originals_would` in a dry run. [The complete destination](guide_complete_destination.md) |
| `log` | The path of the run's log |

A run that stops before its work (a refused command line, a declined confirmation) may print no summary: read the exit code, and treat a missing line as "no result". The exit code is the verdict; the summary is the detail. [Exit codes](#exit-codes).

## The folder `jxl-photo set aside`

A program that lists photos itself should know this folder: `jxl-photo set aside`, at the top of a drive or in the user's own Windows folder. It holds originals that were taken out of the library once their JXL was proven ([what it is](guide_delete_safely.md#the-folder-jxl-photo-set-aside)). Each press of the window has a dated folder in it, with `jxlphoto_set_aside.jsonl`. Every search of the scripts and of the wizard passes over a folder in there that holds this file; the log then says `Passed over N file(s) in 'jxl-photo set aside'`. Without the file it is an ordinary folder. What `--new-export replace` moved out lies in a dated folder of its own, `<date and time> older JXLs, keep`, and each JXL in there is the only file that still gives the older JPEG back: a program that cleans up must leave these alone. The journal's first line tells the two kinds apart, whatever the folder is called now: `"holds": "originals"` or `"holds": "older_jxls"`. The journal is a help, not the truth: which photos lie in the folder is what the folder holds. A photo that jxl-photo [deleted for good](guide_delete_safely.md#deleting-for-good-what-was-set-aside) has a line `"at": "deleting"`, written before the delete, with its SHA-256 and the JXLs that proved it, and then one `"at": "deleted"`. Only the second line means deleted: with the first one alone the run was stopped in that moment, and the photo may lie in the folder, be back at its old place, or be gone.

## The setup for programs

`jxl_photo.py setup --json` prints what the [setup](install.md#which-programs-jxl-photo-runs) shows as one JSON object (ASCII, one line) and ends: exit 0, or 1 with `{"done": false, "error": ...}`. It asks nothing and writes nothing.

| Key | Holds |
|---|---|
| `runs` | One entry per place (`masters` only when one is chosen, `libjxl`, `exiftool`, `magick`): version, folder, `from` (`chosen`, `path`, `own`: the Windows program's, `none`), `ok`, `why` not |
| `path` | The copy other programs run of each tool, or null |
| `list` | The versions registered: `ok`, `why`, `masters_only`, `in_use` (the places) |
| `masters` | The libjxl that makes masters and its lowest real distance (`distance_floor`, null when not known) |
| `file`, `file_problem` | The file of the choice, and why it cannot be used (then no script starts) |
| `tested`, `missing`, `findings`, `thumbnails` | The tested versions, the tools that are missing, the findings, Explorer's thumbnail program |

`setup --json --do ACTION [--program NAME] [--value TEXT]` does one thing. NAME is `libjxl`, `exiftool` or `magick`; for `use` and `as-it-comes` also `masters`.

| ACTION | What it does | `--value` |
|---|---|---|
| `add` | Adds a version to the list | a folder, an archive or a link |
| `download` | Downloads the tested version | |
| `prepare` | Downloads every tool that is missing (no `--program`) | |
| `use` | A place runs this version of the list | its folder |
| `as-it-comes` | A place runs what the PATH gives, or the program's own | |
| `path-on`, `path-off` | On or off the user PATH (never the system PATH) | a folder |
| `forget` | Out of the list; no file is deleted | its folder |

Out come JSON lines: `{"say": ..., "kind": "line"}` to show, and questions, such as `{"ask": "setup.download", "kind": "confirm", "text": ..., "default": false}`. Each question waits for one line, `{"answer": true}`. A `choose` question brings its `options` and takes one of their keys, a `text` question a string. No answer, a broken line, an answer of another kind or a closed pipe is a no, whatever the default is. The last line is `{"done": true, "changed": true}`.

`add` is itself the order to add: a folder with the tested version, or an archive known by its SHA-256, goes into the list without a question (an archive is unpacked and tried for that), also with a closed input. Everything after it is asked: to use it, to put it on the PATH, and, before anything of it is unpacked, an archive that is not known.

## Serve mode

For a program that converts many files, one call each: every call pays Python's start, the imports, the tool checks and a log of its own. `--serve` starts one process with the options every file shares and reads one job per line on standard input. It exists in the **encoder, the decoder and the transcoder** (the recompressor has none), and `jxl_photo.py encode|decode|transcode --serve ...` works the same. The wizard never uses it.

```
py jxl_tiff_encoder.py --serve --mode 0 --distance 0.1 --workers 1 --verify-roundtrip
{"id": "1", "input": "D:\\Photos\\2025 京都 嵐山 [final]\\DSC_0001.tif", "output": "D:\\Archive\\0001"}
```

- **The first line on standard output** presents the process: `{"serve": 1, "version": "<version>", "script": "jxl_tiff_encoder.py"}`.
- **A job** is a JSON object with exactly the string keys `id`, `input` and `output`, both paths absolute, the input existing and the output an existing folder (a single call in mode 2 would create it). Each job runs as `<script> <input> <output> <the options of the command line>` and gets one answer line with the same `id`:

  ```
  {"id": "1", "exit": 0, "outputs": ["DSC_0001.jxl"], "error": ""}
  ```

  `exit` is the code a single call would have ended with ([exit codes](#exit-codes)). Since v2.31.2 the answer also holds `not_perfect`, the job's list of imperfect outputs as in `--summary-json`; a caller that reads only `id`, `exit` and `error` is not affected. `outputs` is the names that were not in the output folder before the job, at its top level: a file rewritten in place (`--overwrite`, a sync) is not listed, and two serve processes sharing a folder see each other's files. `error` is empty on success; on a failure it holds the first two ERROR lines the job logged, joined by ` | `, 1000 characters at most; else what it printed that starts with `ERROR`, else the last line it wrote on standard error, else `see the log: <path>`.
- **A session** with the decoder: the process prints the second line, you send the third, it answers with the fourth (a job whose input does not exist is refused, and the process goes on):

  ```
  py jxl_tiff_decoder.py --serve --mode 0 --workers 1 --depth-policy preserve_original --no-preview
  {"serve": 1, "version": "<version>", "script": "jxl_tiff_decoder.py"}
  {"id": "7", "input": "D:\\Archive\\missing", "output": "D:\\Restore\\0007"}
  {"id": "7", "exit": 2, "outputs": [], "error": "bad job: no input D:\\Archive\\missing"}
  ```
- **A bad job line** (not JSON, other keys, a relative path, a missing input or output folder) is answered `exit` 2 with the reason, and the next job runs.
- **At the end of the input** the last line is `{"end": true, "jobs": N, "failed": M}` and the process exits `0`. Lines are JSON in ASCII (`\uXXXX` for the rest).
- **Standard output carries only the answers.** Nothing a job prints can reach them or fill a pipe nobody reads: the log has every line.
- **One log** for all jobs (`Logs\<script>\..._<pid>.log`), with `serve job <id>: <input> -> <output>` and `serve job <id>: exit N` around each job's lines, written before its answer.
- **It never deletes and never asks.** Before the first job the process exits `2`, with the reason on standard error, when the command line holds `--delete-source`, `--delete-skipped`, `--delete-confirm-off`, `--clean-staging`, `-h` or `--version`, or the effective settings have `DELETE_SOURCE` or `DELETE_SKIPPED` on. It refuses each script's maintenance modes too: the encoder's `--restamp-moved`, `--restamp-then-sync`, `--clear-icc-cache` and `--provenance adopt`; the transcoder's `--repair-jbrd`, `--auto-repair-jbrd` and `AUTO_REPAIR_JBRD` on. It never sends an original either: `--on-imperfect complete` or `all`, a per-class `send` or `ON_IMPERFECT` set in the script is refused the same way. A temp folder with a `%` is refused as it is in a single run.
- **An unexpected error** in a job is answered (`exit` 2) and the process ends, so nothing half done reaches the next job. On Windows the process and everything it started (cjxl, djxl, ImageMagick, ExifTool) end together, however it ends.
- **Ctrl+C** ends the process with `130`. An idle process, one waiting for the next job, ends only when its input moves: the Ctrl+C is acted on when the program sends a line or closes the pipe, not before. The log says `Interrupted (Ctrl+C) while waiting for the next job`.
- **The per-file state is cleared before each job**: a file rewritten between two jobs, with the same size and date, is read again.

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

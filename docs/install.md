# Installing jxl-photo (the Python version)

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

*This page is about the menu and the scripts. Using the window? [Find by task](README.md#i-want-to) leads to its pages.*

> Rather not install Python and the tools? A Windows program packages
> everything: see [jxl-photo as a Windows program](related_projects.md#jxl-photo-as-a-windows-program).

## The easy way: `python jxl_photo.py setup`

Install Python 3.9 or newer — 3.12 or newer recommended ([why](#which-python)) —
(from python.org, with "pip" and "Add to PATH" ticked), copy
the release's files into one folder, then, from that folder:

```powershell
python jxl_photo.py setup
```

It shows what a program started now would run, and what is wrong with it:

- **The tools** the scripts find on PATH — libjxl (`cjxl`, `djxl`, `jxlinfo`),
  ExifTool and ImageMagick: which copy runs, its folder and version, and whether
  it comes from the user PATH or the system PATH. It finds a tool that is
  missing or does not run, a libjxl whose `cjxl`, `djxl` and `jxlinfo` come from
  different folders or versions, an old or 8-bit (Q8) ImageMagick, several
  copies of one tool, PATH entries whose folder is gone or that appear twice, and
  an ExifTool in a folder whose name Windows' code page cannot hold (its launcher
  fails there; the fix is the folder's short name).
- **The Python packages** (numpy, tifffile, imagecodecs, Pillow, rich) and pip,
  for the Python that runs the setup — run it with the same command you use for
  the scripts (`python` or `py`); it says when `py` starts another Python.

Then it offers the fixes. `[e]`, there when a tool is missing, downloads all that
are missing with one question and puts them to use in jxl-photo; `[f]` goes through
what it suggests; `[1]`, `[2]`, `[3]` open a tool
([which programs jxl-photo runs](#which-programs-jxl-photo-runs)); `[p]` installs or
upgrades the packages with pip (the command is shown first). Every change is shown
and asked first.

- It writes the **user PATH** only, putting the new folder first. A copy on the
  **system PATH** wins over any user entry (Windows puts the system PATH first):
  then the setup offers to remove that system entry, which needs one
  administrator prompt; say no and nothing changes. That administrator step
  runs your own `python.exe` and this folder's `jxl_photo.py`, so it trusts
  whoever can change those files; the SHA-256 it checks on the plan proves the
  plan arrived unchanged, not who wrote it.
- Every change is backed up first in `%LOCALAPPDATA%\jxl-photo\path-backups\`
  (one file per change, plus `changes.log`); `[z]` undoes the last one.
- `[d]` downloads the versions this release was tested with (the ones
  the Windows program brings, below) into `%LOCALAPPDATA%\jxl-photo\tools\<tool>-<version>`
  (`--tools-dir DIR` for another folder) and checks each file's SHA-256 before
  anything is extracted or run. Older version folders stay, to go back to. When a
  download fails it asks what to do: again, or
  [a link, an archive or a folder](#a-link-an-archive-or-a-folder) of yours.
- Programs already open keep their old PATH: open a new window afterwards (a
  scheduled task may need you to sign out and in again).
- `python jxl_photo.py setup --check` only reports: it asks nothing, writes
  nothing, and exits 1 when something is an ERROR.

The wizard's menu `D` (dependencies) offers the same setup after its check. The
Windows program has it too, as `jxl-photo.exe setup`: without the Python packages,
and with its own tools as the starting point. Its window has the choice of programs
in *Settings*, *Programs*, without the PATH ([more](window.md#programs)).

## Which programs jxl-photo runs

By default jxl-photo runs the tools the PATH gives (the Windows program: its own).
The setup can give it a copy of its own instead, which counts **before the PATH**,
for jxl-photo alone. Open the setup, then a tool (`[1]` libjxl, `[2]` ExifTool, `[3]`
ImageMagick):

| Key | What it does |
|---|---|
| `[c]` | Choose what jxl-photo runs, from its list. The first line is always "as it comes": the PATH's copy, or the Windows program's own |
| `[a]` | Add a version to the list: a folder, an archive or a link. A libjxl must bring a small test picture back unchanged. Then it asks whether to use it, and whether to put it on the PATH too |
| `[d]` | Download the tested version, and add it |
| `[x]` | Take a version out of the list. No file is deleted: the folder is named, delete it yourself |
| `[p]` | Put a version on your user PATH, for other programs |
| `[r]` | Take a version off the PATH. It says which copy the other programs run then, or who looks for the tool there |

**Several libjxl.** libjxl has two places: **masters** (TIFF to JXL) and **everything
else**. libjxl 0.11.2 can be chosen for masters only. It encodes below distance 0.05
([the distance floor](behavior_and_limitations.md#the-distance-floor-depends-on-your-cjxl-005-from-libjxl-012-on-001-on-011)),
which newer ones do not. **It is worth it only when you ask for 0.01**: 8 to 12 dB finer
than 0.05 on eight real photos, in files 1.5 to 2.4 times as large. At 0.05 it gains
nothing: within 1 dB of 0.13.0 on those photos, and up to 3 dB coarser on made pictures. For
copies it is no choice: it would lay a smaller copy of a turned photo on its side, and
it cannot prove a JPEG archive before the JPEG is deleted. Masters you already have
stay as they are: a version alone makes nothing again.

**A choice that cannot be obeyed stops the run** before anything is written (exit code
2): the folder is gone, a disk is not connected, a program does not start, the folder
holds another version. Another version never runs in its place
([the messages](messages.md#errors-at-the-start-of-a-run)). Every log names the
copy that ran: `Program: libjxl 0.11.2, chosen in jxl-photo for masters: C:\...`.

The choice is a small file, `.jxl_photo_programs.json`, in your user folder: every copy
of jxl-photo of the same Windows user reads it, the Windows program and scheduled runs
too, from their next run on. A file of that name next to the scripts comes first
(a portable install), and `JXLPHOTO_PROGRAMS` names another one or, empty, turns the
choice off ([environment variables](automation.md#environment-variables)). A task that
runs under another account sees that account's file. It stays as it is when you update
jxl-photo; versions up to v2.31.2 do not know it and run the PATH's tools.

### A link, an archive or a folder

`[a]` takes any of the three. An archive must be a zip or 7z, at most 400 MB; a link
must begin with `https://`, and every address it leads to is checked too.

- **The tested archives, and libjxl 0.11.2's `jxl-x64-windows-static.zip`**, are known by
  their SHA-256, wherever they come from: no more questions about them.
- **Any other** is only looked at first. The setup says the version the archive names
  itself, its SHA-256 and where it is from, and asks; nothing of it is unpacked or run
  before your yes. Say yes only to an archive whose source you trust.
- An archive with a path that leaves its folder, a link inside, or without the tool's
  programs is refused. Your own archive file is only read.

### The missing Visual C++

ImageMagick's portable build (the one `[d]` downloads) needs the Microsoft Visual C++
Redistributable (x64). libjxl and ExifTool do not. Without it `magick.exe` ends with exit
code 3221225781 (`0xC0000135`), and the setup says so. To install it:

```powershell
winget install Microsoft.VCRedist.2015+.x64
```

The copy already downloaded is kept: add its folder with `[a]` afterwards.

## By hand

### 1. Python 3.9+ (3.12+ recommended) and packages

```powershell
pip install tifffile numpy pillow rich imagecodecs
```

Install them in the same Python you will run the scripts with.

#### Which Python

Every Python from 3.9 to 3.15 runs the scripts and writes the same files. 3.12
or newer is recommended, because before **Python 3.12.7** the output folder must
come right after the input, before any option:

```powershell
python jxl_tiff_encoder.py "D:\Photos\TIFF" "D:\Photos\JXL" --mode 2    # every Python
python jxl_tiff_encoder.py "D:\Photos\TIFF" --mode 2 "D:\Photos\JXL"    # 3.12.7+ only
```

On an older Python the second form stops with a usage error (exit code 2) and
writes nothing (on 3.13.0 too). That is Python's own command-line parser, fixed
in 3.12.7 and 3.13.1; the
wizard, its presets and its manifests always use the first form.

**Python 3.9, one known limit.** On 2026-12-01 the whole test suite ran on 3.9,
3.12 and 3.15 (the version-sensitive tests on 3.10, 3.11, 3.13 and 3.14). On 3.9 it
found one problem, and only that one: a recursive TIFF → JXL run stops with an error
when the library holds a folder that Windows cannot open by its name (a name ending
in a dot, left by another system or a copy tool). 3.12 and 3.15 skip such a folder
and say so. On 3.9, rename that folder, leave it out with `--exclude-folders`, or use
a newer Python. Python 3.9 to 3.11 also stop at a folder link that leads back to a
folder above it.

### 2. External tools (download the executables, not the source code)

| Tool | Download URL | What to download | Extract to |
|------|-------------|------------------|------------|
| **cjxl / djxl** | https://github.com/libjxl/libjxl/releases | `jxl-x64-windows-static` (a `.7z` for 0.13.0, a `.zip` for older releases; **not** `jxl-x64-windows`, which has only DLLs) | `C:\tools\libjxl\` or your choice |
| **exiftool** | https://exiftool.org | `exiftool-XX.XX_64.zip` (**not** the `.tar.gz`, which is Perl source) | `C:\tools\exiftool\` or your choice |
| **ImageMagick** | https://imagemagick.org | Installer `.exe` (Q16-HDRI x64) | Default location |

The scripts find exiftool under either name, `exiftool.exe` or the download's `exiftool(-k).exe`.

`jxlinfo.exe` comes in the same libjxl zip, next to `cjxl.exe` and `djxl.exe`: keep the three together. The scripts ask it whether a JXL holds float or animated content (and came from a rotated JPEG); without it they warn once and read both from the JXL's header themselves (a delete that cannot tell keeps the JXL).

Tested with libjxl 0.13.0 (0.12.0 still works; 0.11.2: for masters only, [why](#which-programs-jxl-photo-runs)), exiftool 13.59, ImageMagick 7.1.2-27, numpy 2.5.1, tifffile 2026.6.1, Pillow 12.3.0, imagecodecs 2026.6.26 and rich 15.0.0. The scripts detect the libjxl version and adapt. ExifTool 12.71 is the oldest the scripts are tested with: an older one still runs, but each run warns once, ExifTool then adds EXIF tags the photo did not have, and the metadata check keeps the source of every file where that happened (`python jxl_photo.py setup` shows it as a warning, not an error). numpy and tifffile are needed by the encoder and the decoder to run at all (setup reports them as an error); numpy and imagecodecs are also what the transcoder compares pixels with before it deletes a JPEG or PNG for its lossy JXL: without them that source is kept, with a `KEEP` line. A high `--workers` is safe: the encoder and the recompressor run only as many cjxl at once as the free memory holds ([how much each takes](README_jxl_tiff_encoder.md#ram-per-worker)).

### 3. Add to PATH (PowerShell)

**Replace the example paths below with YOUR actual installation paths:**

```powershell
# EDIT THESE PATHS to match where YOU extracted the tools:
$myPaths = @(
    "C:\tools\libjxl\bin",                           # where cjxl.exe, djxl.exe and jxlinfo.exe are
    "C:\tools\exiftool",                              # where exiftool.exe is
    "C:\Program Files\ImageMagick-7.1.1-Q16-HDRI"     # where magick.exe is
)

# Add to user PATH
$p = [Environment]::GetEnvironmentVariable("PATH", "User")
[Environment]::SetEnvironmentVariable("PATH", ($myPaths -join ";") + ";$p", "User")

# RESTART your PowerShell/terminal after this!
```

### 4. Verify

Restart PowerShell, then:

```powershell
cjxl --version          # cjxl v0.XX.X
jxlinfo -h              # prints its usage (it comes in the same zip)
exiftool -ver           # 12.71 or newer
magick -version         # ImageMagick version
python -c "import tifffile, numpy, PIL, rich, imagecodecs; print('All Python packages OK')"
py jxl_photo.py         # from the repository folder
```

You should see: `[✓] cjxl/djxl | [✓] exiftool | [✓] magick | [✓] tifffile | [✓] imagecodecs | [✓] pillow | [✓] rich`

### Troubleshooting

| Problem | Cause | Solution |
|---------|-------|----------|
| `cjxl` not recognized | Downloaded `jxl-x64-windows` (runtime DLLs only) | Download `jxl-x64-windows-static` |
| `exiftool` not recognized at the prompt | Its folder is not on PATH, or the file is still named `exiftool(-k).exe` — the scripts accept that name, your shell does not | Add the folder to PATH (step 3) and reopen the terminal; rename or copy to `exiftool.exe` if you want the bare command to work too |
| `exiftool` returns nothing | Downloaded `.tar.gz` (Perl source) | Download `.zip` with `_64` suffix |
| Each run warns `ExifTool X is older than 12.71` | Your ExifTool is older than the one the scripts are tested with (it adds EXIF tags the photos did not have) | Update it: `python jxl_photo.py setup`, `[d]` downloads the tested version |
| `jxl_photo_common.py is missing next to ...` or `jxl_photo_common.py is version ... and ... is ...` | Only some of the files were copied, or files from two releases were mixed | Keep every `.py` file of one release together in the same folder: the five scripts and `jxl_photo_common.py`, which holds the code they share |
| `ModuleNotFoundError` | Packages in different Python version | Run `python -m pip install tifffile numpy pillow rich imagecodecs` with the Python you run the scripts with |
| PATH not working | Terminal not restarted | Close and reopen PowerShell completely |
| The setup says `NOT_AN_EXE` | A `.cmd`/`.bat` shim, for example from a package manager, is on PATH instead of the tool: `where` finds it, but the scripts start `cjxl`, `exiftool`, ... directly and Windows then runs only an `.exe` | Put the folder of the `.exe` itself on PATH (`[p]` in the tool's menu), or add it to jxl-photo's list (`[a]`); for ExifTool, remove a shim named `exiftool` that sits before a working `exiftool-k.exe` or `exiftool(-k).exe` |
| The setup says `PYTHON_FOLDER_COPY` | A copy of the tool sits next to `python.exe`: Windows starts it before anything on PATH, so every script runs it | Move or delete that file by hand if it is not the copy you want (the setup never touches files outside PATH), or choose a copy in the setup (`[c]`): a chosen one always runs |
| The setup says `CURRENT_FOLDER_COPY` | A copy of the tool is in the folder you start the scripts from: a script started there runs it before anything on PATH | Move or delete it by hand, or start the scripts from another folder |
| The scripts run another ExifTool than the one the setup shows | One case the setup does not see: the PATH has ExifTool only as `exiftool-k.exe` or `exiftool(-k).exe`, and the folder you start the scripts from holds an `exiftool.exe`. The scripts look for the name `exiftool` first and find it there (unless `NoDefaultCurrentDirectoryInExePath` is set) | Move or delete that `exiftool.exe`, or start the scripts from another folder |

Problems after the install (a run that stops before the first file, a run that seems stuck, a viewer): [messages.md](messages.md#errors-at-the-start-of-a-run).

Setup feels heavy? [tiff-workflow](related_projects.md#a-simpler-tiff-only-alternative) needs no libjxl at all.

← [JXL Photo](../README.md) · [All pages](README.md) · [Menu and scripts](python.md)

# The window

← [JXL Photo](../README.md) · [All pages](README.md)

How to start the program, what each tab is for, and where it keeps its things. Five tabs have their own page: [Compare](window_compare.md), [Convert](window_convert.md), [Sync](window_sync.md), [Lists](window_lists.md), [Free up space](window_free_space.md).

## First start

Download, unzip, double-click: [the four steps on the main page](../README.md#download-and-first-start).

**Windows shows a blue page?** Click *More info*, then *Run anyway* ([with pictures](#windows-protected-your-pc)). You can also drop a folder or some photos on `jxl-photo` in Explorer: it opens with them. If it does not open, or opens in a window of Edge: [what to do](troubleshooting.md#the-program-does-not-start).

## The tabs

| Tab | For |
|---|---|
| **Photos** | Choosing photos, and seeing what was found |
| **Compare** | What each quality does to a photo, before you convert anything |
| **Convert** | Making the new files, where you want them, and getting a TIFF or JPEG back |
| **Sync** | Folders that change: finding what is new, and making only that |
| **Lists** | Several folders in one job, each in its own way |
| **History** | What was done, and which photos need a look |
| **Free up space** | Taking originals that have a checked JPEG XL file out of the library, and putting them back |
| **Settings** | At the bottom left. Once Sync or Lists has something to look after, those two stand at the top |

## Photos

![The tab Photos with a folder of 27 JPEG XL files; under each one, how it is stored](images/photos_jxl.jpg)

Drop photos or a folder anywhere on the window, or use *Choose a folder* and *Choose photos* (later *Open a folder* and *Pick photos*). It takes TIFF, JPEG, PNG and JPEG XL. Folders inside the folder are included, up to 20,000 photos. With more, it takes the first 20,000 and says so.

- **On the right** is what was found, by kind. Take the tick away from a kind to leave it out. If a folder holds TIFFs and JXLs, the JXLs start without a tick: they are usually the results of those TIFFs.
- **Colours** are counted there too, such as "37 ProPhoto, 10 sRGB, 13 without a profile". Rest the pointer on a photo to see its own.
- **Film scans** are recognised, labelled and counted. As masters they are kept without loss, unless you [choose otherwise](window_convert.md#under-more-options). If the count is too low, convert that folder with distance 0 ([how a scan is recognised](film_scans.md#how-a-scan-is-recognised)).
- *Can't be used* means the file is damaged, or not a kind of image JXL Photo converts.
- **Size** changes how large the photos are shown (also Ctrl and the mouse wheel). No file is changed. *Fill the page* goes back to the usual size.
- A click on a photo opens it in Compare.

Under a JPEG XL, a label says how the photo is stored:

![Three JPEG XL files with their labels: lossless 16-bit, lossy d0.1, JPEG inside](images/labels.jpg)

| Label | What it means |
|---|---|
| **lossless 16-bit** | Every pixel is the same as in the file it was made from; 16-bit is its depth |
| **lossy d0.1** | Made with lossy compression, and at which [distance](window_compare.md#distance). If no number is shown, the file does not say which, or it can't be confirmed |
| **JPEG inside** | A whole JPEG, only packed smaller: the very same file can come back |

## History

![History: one damaged photo that needs a look, and four past runs](images/history.jpg)

Every conversion, every step of Sync, and all that *Free up space* did is listed here; the last 200 are kept. On top are the photos that **need a look**, sorted by what you can do: *Run again*, *Look at the photo*, or *Good to know; nothing to do*. Each has its reason and a link to the file, and its log, if a script got as far as writing one. *Seen* takes it off the list. A photo that a later run converts without trouble leaves the list by itself. If a run wrote into several folders, they are named.

**Do it again**, beside a conversion, opens the same photos in Convert with the same choices. Nothing starts until you press the button there. What is no longer so, such as a photo that is gone, is said.

*Clear the history* forgets the list. Photos and logs stay.

## Settings

| Part | What you can choose |
|---|---|
| **Appearance** | Language (English, Portuguese, Japanese), dark or light, larger text, and the grey around the photos |
| **Compare** | Whether the other distances are worked out while you look at one |
| **Performance** | How much of the computer a conversion may use (below) |
| **Working folder** | Where files needed only for a moment go (below) |
| **Sync** | Your own JXL Photo folder, only if you already use the scripts with presets. Also *Open the JXL Photo menu*: a text window that can do everything |
| **Care of the archive** | Whether the JXLs of a folder are in order: packed JPEGs that still come back, camera data for IrfanView, small pictures for Explorer. What can be mended, it mends without compressing anything again ([more](#care-of-the-archive)) |
| **Logs and data** | Opens the folder with the logs, and the one with everything the program keeps |
| **Programs** | Which programs do the work, small pictures in Explorer, news of a new version (below) |

### Performance

**How much of the computer to use** is the choice every conversion begins with: *Light*, *Normal* or *Maximum* ([what each is like](window_convert.md#how-much-of-the-computer-to-use)). Most people need nothing else here. Until you choose something, the limits are those of the scripts' settings; Sync takes only the priority from here. The rest is for fine tuning:

- **Photos at a time, at most:** how far the number in *Details* can go. *Maximum* does not go beyond it either.
- **Limit by the free memory:** makes fewer photos at a time when the memory is short. Leave it on.
- **How much of the free memory to use,** and **which memory to count.** Above 100% the memory may run out and a photo may fail. Nothing is lost: run it again.

### The working folder

Before a photo is ready, the program needs room for files it uses only for a moment: test results in Compare, half-finished copies in Convert. They are never your photos, and they go away by themselves. The usual place is fine for most people.

Choose another one when your main drive has little room, or when you have a faster one; best is an SSD that is not the drive of your photos. The program makes a folder of its own there, `jxl-photo temporary files`, and empties only that. It refuses places that would cause trouble, and says why: a network drive, a memory stick, a cloud folder such as OneDrive, a folder with photos in or around it, or a drive with less than 2 GB free. If the chosen place is missing one day, the usual one is used until it is back.

### Programs

- **Small pictures of JXLs in Explorer:** *Turn on* makes Explorer show them, in the right colours, for your Windows user only. JXLs made from then on carry a small picture inside, so they show at once. *Turn off* takes it away again.
- **Say when a new version is out:** once a week the window asks GitHub and shows one line if there is one. It downloads nothing. *No* switches it off.
- **Choose other versions** of libjxl, ExifTool or ImageMagick: only for those who have a reason to. A new version is tried before it is used, and *Use the recommended one everywhere* goes back. The choice counts for the window, the menu and scheduled tasks alike ([more](install.md#which-programs-jxl-photo-runs)). *Optional programs* is only for those who use [photo-origin-tag](window_sync.md#the-origin-of-each-photo).

## Before you trust it with an archive

- **When may the TIFFs go?** Nobody has to delete them to gain from the small files: a second copy that fits on another disk is the first use. *Check every file* ([what it finds, and what happens if it fails](window_convert.md#masters-to-keep)) proves the same pixels at distance 0 and the same picture above it, not how your programs show it. So first copy the masters to another disk, and open some in the programs you use. Then [Free up space](window_free_space.md) takes the TIFFs out in two steps, and the first one can be undone.
- **A crash or a power cut?** A new file gets its name only when it is whole. Run the same thing again: it makes what is missing ([more](window_convert.md#run-it-again)).
- **Do your photos depend on this program?** No. JPEG XL is an open standard: other programs open the masters, and the free libjxl turns them back into pictures. From a lossy master, libjxl alone writes a general colour profile in place of your own. Your profile is kept in the file, and *Get the TIFF back* puts it back. With some scanner profiles, only the TIFF from JXL Photo has the right colours ([more](troubleshooting.md#colours-look-wrong)). A packed JPEG comes back with libjxl alone.
- **What does not come along?** Photoshop layers, the file's own date (the day of the photo stays in the camera data), and files beside the photo, such as `.xmp`. Transparency and further pages do. [The full list](behavior_and_limitations.md#what-a-jxl-cannot-hold)
- <a id="care-of-the-archive"></a>**Can the archive be checked years later?** One file: open it alone in *Photos*, and *How this JXL was made* says whether the picture data is as it was written. A folder: *Get the TIFF back* or *Get the JPEG back* into an empty folder checks each file and lists the damaged ones. Packed JPEGs: *Settings*, *Care of the archive*, *Look now* makes each one again in memory, compares it, and changes no file. It also holds the picture data of every other JXL against what was noted when it was made, and opens those in which nothing was noted, which takes about half a second for each photo of 30 megapixels. *Do not come back* is said only after two checks: keep those JPEGs if you still have them, or look for the JXLs in your backup. *Could not be read now* says nothing against a file, and files that wait in the cloud are not downloaded. Best not while Sync renews JXLs in that folder: a file that is just being read can't be replaced, and that photo is left for the next run. Masters from before v2.31.1 or from other programs, and packed JPEGs without `checksums.md5`, have nothing to be held against.
- <a id="put-in-order"></a>**Can JXLs from long ago, or from other programs, be put right?** After that look, *What can be put in order* lists what was found, with a tick each: camera data that IrfanView does not show, packed JPEGs that only come back after a mend, and lossless JXLs without a small picture for Explorer. The button writes those files again, one by one: each new copy is proven first, the picture and the date stay the same, and a file that anything is odd about stays as it was. The mend of a packed JPEG is off at first: the same picture comes back, but not the original JPEG byte for byte, so keep the original if you still have it. Afterwards, and later in *History*, a list says what was written, what stayed, and why. Have a backup of the folder, as for anything that writes into finished files.<br>![Care of the archive after a look: 4 JXLs that can be put in order, with a tick for each kind, and 16 packed JPEGs that come back byte for byte](images/care.jpg)
- **Does it use the internet?** Once a week it asks GitHub for a new version; *Settings*, *Programs* switches that off. It downloads only what you ask for, and sends no photos.

## Known limits

- **Folders renamed or moved after a conversion:** a master notes the place its TIFF had. Until the new one is written down there ([how](window_sync.md#when-a-folder-gets-another-name)), Convert does not count it as made from this TIFF, and *Free up space* leaves the TIFF where it is.
- **Disks that are not connected:** nothing in their folders is counted or made until they are back.
- **Network drives (a NAS):** not tried yet. The working folder has to be on a drive of this computer, and Sync does not ask about a folder with a new name there.
- **Folders behind a link (a junction):** *Care of the archive* leaves them out and says so. So do Convert, *Lists* and *Sync* where they take only what lies in the folders `_EXPORT`. Choose the link itself as the folder.
- **New, and not tried with thousands of real photos yet:** *Care of the archive*, the new name of a folder, and *Make these again…* in Sync. Have a backup before you press their buttons.
- **A folder list that is open in Excel** can't be saved from here. Close it there, then save again.
- **Two photos with one name** are told apart by the moment they were taken. If one of them does not say it, as with many scans, the second can be taken for done, or in Sync replace the JPEG XL file of the first. Give each roll its own folder.

## "Windows protected your PC"

Click **More info**, then **Run anyway** ([why it comes](../README.md#download-and-first-start)). Windows normally asks only the first time.

| ![Windows' blue page: click the link More info](images/protected_1.png) | ![The same page with the button Run anyway](images/protected_2.png) |
|---|---|
| First: the link **More info** | Then: the button **Run anyway** (both drawn after Windows' own pages) |

Some Windows 11 computers have **Smart App Control** switched on. It blocks JXL Photo, because the program has no digital signature yet, and its window ("Smart App Control blocked an app that may be unsafe") has no "Run anyway". It can't be told to let one program through. It can be switched off (Windows Security, *App & browser control*, *Smart App Control settings*), but that lowers the protection of the whole computer, for every program: decide for yourself whether it is worth it. On a Windows with the updates of 2026 it can be switched on again later. Whether [the scripts](python.md) run there has not been tried.

## Check your download

If you would rather be sure that the file is the one from the release page, compare its SHA-256, a fingerprint of the file. Open the folder with the zip in Explorer, type `powershell` in the address bar, press Enter, and type:

```powershell
Get-FileHash .\jxl-photo-3.0.0-beta2-windows-x64.zip
```

The long number must be the one in `SHA256SUMS.txt` on the release page. Capital or small letters make no difference. The zip is built on GitHub from the source code, and GitHub signs that it was. Its own tool, [gh](https://cli.github.com), can check that: `gh attestation verify .\jxl-photo-3.0.0-beta2-windows-x64.zip --repo rsilvabr/jxl-photo`

## Where things are kept

| What | Where |
|---|---|
| Your new photos | In the folders Convert names before it starts, usually one beside the photos' own |
| Originals you set aside | `jxl-photo set aside` at the top of their drive ([more](window_free_space.md#where-they-go)) |
| Settings, history, logs, temporary files, folder lists made here | `%LOCALAPPDATA%\jxl-photo-gui` (*Settings*, *Logs and data*, *Open the folder*) |
| Temporary files, if you chose a place | `jxl-photo temporary files` in that place |
| Presets, also those of routines and lists made here, and the menu's settings | `.jxl_tools_config.json` in your user folder ([more](README_jxl_tools.md)) |

## Update

Close the program. Unzip the new version, and copy what is in its folder `jxl-photo` over what is in your old one. Settings and history are kept, because they are kept elsewhere. If you start with a new folder instead and use folder lists made by the menu, copy `scripts\manifests` across. Coming from version 2: [what to look at](upgrading.md#v300-beta1-the-windows-program-from-jxl-photo-exe).

## Remove the program

1. If you set originals aside, put them back. If you turned on the small pictures in Explorer, turn them off in *Settings*, *Programs*. If you made routines or lists, forget them in *Sync* and *Lists*.
2. Delete the program's folder. If the menu saved folder lists there (`scripts\manifests`), keep a copy if you want them.
3. Delete `%LOCALAPPDATA%\jxl-photo-gui`: type that into Explorer's address bar to get there. Your photos are never in it.
4. If you chose a working folder, look there for `jxl-photo temporary files`. It normally goes by itself when the program closes.
5. If you used the menu, it leaves its settings file (above), logs in `%LOCALAPPDATA%\jxl-photo` and a small cache in `%APPDATA%\jxl-photo`.

← [JXL Photo](../README.md) · [All pages](README.md)

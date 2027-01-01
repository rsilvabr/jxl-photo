# Convert: what photos can become

← [JXL Photo](../README.md) · [All pages](README.md) · [The window](window.md)

Choose photos in the first tab, then say here what they should become. The panel on the right tells what will happen before you start.

![Convert: masters to keep, and in the panel the new folders with how many files come into each](images/convert.jpg)

**Your originals are only read.** Nothing is moved, deleted or replaced. The new files go into a new folder beside the photos' own, for example `Travel - JXL masters` beside `Travel`, with the same folders inside. You can choose [another place](#where-the-new-files-go). A file that is already there is skipped, never replaced, so you can run the same thing again for what is missing.

## Which one?

The window offers only what fits the photos you chose.

| Task | From | You get |
|---|---|---|
| **Masters to keep** | TIFF, PNG, JPEG | JPEG XL files that stand in for the originals: full size, up to 16 bits, with the colour profile and the camera data |
| **sRGB copies** | All | Full size, in the colours every screen and the web understand |
| **Smaller copies** | All | Resized, sharpened, in sRGB. It starts with the recipe for the phone |
| **Lighter JPEG XL** | JPEG XL | The same size and colours, more compression |
| **JPEGs kept whole, smaller** | Only JPEGs | JPEG XL files 12 to 20 % smaller. The very same JPEG can come back |
| **Get the TIFF back** | JPEG XL | 16-bit TIFFs, to edit again |
| **Get the JPEG back** | JPEG XL made from a JPEG without loss | The same JPEG file |

### Masters to keep

Choose the distance: 0.1 is a good start, 0 is identical and several times larger. *See it on a photo* takes you to [Compare](window_compare.md). Up to 0.3 the result is a master, above that a good copy. Keep the TIFFs in any case: *Free up space* takes them only up to 0.1.

The distance applies to TIFFs from a camera or an editor. Three kinds are kept without loss instead:

- **Film scans.** Grain is hard to compress, and a scan is work you do not want to do twice. Another distance for them is under [More options](#under-more-options). The pages of a scan, such as the infrared one, are kept too, as files of their own.
- **JPEGs and PNGs.**
- **8-bit TIFFs**, when you choose 0.1 or lower. At 8 bits the lossless file is small already.

**Check every file** starts switched on. Each JPEG XL made from a TIFF is opened again and compared with it, page by page. With lossless compression, every pixel must be the same. With lossy compression, it must be the same picture, by its brightness and by how far the pixels are from the original. That finds a black, cut or wrong picture; how good it looks is for [Compare](window_compare.md) to show. If the check fails, the new file is removed and the window lists the photo. A JPEG is compared byte by byte (below); a PNG gets no such check.

### sRGB copies

As **JPEG** they open everywhere. *JPEG quality* is a scale of its own: higher is better, and from 90 upwards the colour keeps its full detail. As **JPEG XL** they keep 16 bits and are better for their size, but need a program that opens them. As **PNG** they are stored without loss, but much larger; 8 bits are for showing and printing, 16 for somebody who edits them further.

### Smaller copies

The recipe for the phone is 3072 pixels on the long side, sharpened for screens, distance 1. Change what you like; one click brings the recipe back. A photo that is smaller already is never enlarged. As JPEG XL, the copies can also keep the photo's own colours (*Colours*, *as they are*).

### Lighter JPEG XL

For masters that should take less room elsewhere, such as on a second computer. It starts at distance 1, with the whole size and the photo's own colours; it can resize and sharpen too. The masters stay as they are. What the files have lost already does not come back, so a second loss is added to the first, and the panel says for how many. At the whole size, film scans without loss are left alone, and so is what was saved at the same distance or a higher one. A file that would not get smaller is copied as it is.

### JPEGs kept whole, smaller

The JPEG is not made anew, only packed tighter. *Masters to keep* does the same with a JPEG; choose it when TIFFs and JPEGs go together. With *Check every file*, each one is unpacked and compared with the JPEG, byte by byte. If one can't be proven the same, the window lists it: keep that JPEG.

In the new folder there is a small file, **`checksums.md5`**. Keep it beside the JXLs: with it the program can later prove that the JPEG that comes back is the same one. A few rare JPEGs, or some with a long video inside, cannot be packed. They are listed and stay as they are.

## The way back

Open the folder with the JPEG XL files in *Photos*, then go to Convert. Both ways write new files, never over your originals.

- **Get the TIFF back** makes a TIFF with the pixels, the profile and the data of the master, with the master's own depth: 16 bits, or 8 if it had 8. (*More options* can ask for 8 bits, for a program that opens no 16. That TIFF holds less than the master, so keep the master.) From a lossless master you get the original's pixels exactly; from a master at 0.1 you get the master's pixels: close to the original's, not identical. Either way it is a new TIFF file, not the old one byte for byte. The pages of a scan become one TIFF again; if one is missing, it is made of those that are there, and the window says so.
- **Get the JPEG back** takes out the JPEG that was packed. *The very same files: every byte checked* means it was compared with `checksums.md5`. Without that file the JPEG comes back too, but "unproven".

## Where the new files go

![The other ways opened: in a subfolder, with the photos; the panel shows the new folders inside each folder](images/convert_ways.jpg)

A new folder beside is right for most people; *Change the folder* takes another one. *Other ways (modes 0 to 8)* opens the rest. Point at one and the panel shows your own folders with what would come into them.

| Place | What it does | Mode |
|---|---|---|
| **Next to each photo** | The new file beside its photo: *with subfolders*, or *this folder only* | 8, 0 |
| **In a subfolder, with the photos** | A new folder inside, one for TIFFs and one for JPEGs and PNGs: *in each folder*, or *this folder only* | 3, 1 |
| **In a folder beside each folder** | One folder of a *fixed name*, or each folder's own name *renamed*: TIFF becomes JXL | 5, 4 |
| **All in one folder** | You choose it. The subfolders are not kept | 2 |
| **Inside the export folders** | Only photos that are in folders such as `_EXPORT`: *from all*, or *from one only*. Yours have another name? Choose it there; it can't be the name of the open folder or of one above it | 6, 7 |

The numbers are those of the menu and the scripts. [All of them in one picture](modes.md)

- **What a way leaves out** is counted in the panel, with the reason; *See which* names the photos. The two ways of the export folders, 6 and 7, go through no link made with `mklink`: photos behind one are left out, and to convert them you open the link itself as the folder ([why](modes.md#modes-6-and-7)).
- **One line may propose a way:** the one you used last time, the folder you chose for these photos last time, or the export folders if photos are in them. Pressing it only chooses; nothing starts.
- **The choice holds for the open folder.** The next folder begins with a new folder beside.
- **Some ways are dimmed,** with the reason: a TIFF that comes back never goes into the original's place, and a copy never takes a photo's own name.
- **The names of the folders** come from your own JXL Photo folder, if you chose one in *Settings*, *Sync*. [History](window.md#history) names the folders a run wrote to.

## Photos that were made from others

If a folder holds copies, or TIFFs that came back, beside the photos they were made from, Convert leaves them out and says how many. *Include* takes them in. *Photos* still shows them all. A TIFF or JPEG that came back is left out only while it is as it came: once you edit it, caption it or rate it, it is a photo like any other. When the program is not sure, it takes the file for a photo; a master made from a TIFF is never left out for this. One thing it cannot see: a smaller or sRGB copy that you retouched afterwards still counts as a copy. *Include* takes it in.

## Colours

The panel says what happens to them: *they stay as they are*, or, for example, *from ProPhoto to sRGB*. Photos without a profile are taken as sRGB in copies, and counted. A grey photo stays grey.

## Under "More options"

Most people need nothing here. *n changed* counts what is not as usual, and *Back to the usual* takes it back. Only what fits the task is shown; [Check every file](#masters-to-keep) and [How much of the computer to use](#how-much-of-the-computer-to-use) stand here too.

| Option | What it is for |
|---|---|
| **Effort** | Higher is slower and a little smaller. 7 is a good balance |
| **Film scans** | A distance of their own for scans; without loss unless you change it. A scan can only be redone from the film: what is lost here, only scanning again brings back. The choice ends with the photos that are open |
| **Originals of incomplete JXLs** | A JPEG XL file can't keep everything, such as layers. *Only name them* lists those photos at the end. *Copy them too* also puts a copy of the original beside its JPEG XL file |
| **Other colours** | For smaller copies: Adobe RGB, or *A profile file…*, for a print shop that asks for it. The file must be the profile of a screen, a printer or a working space for red, green and blue; one that can't serve is refused, with the reason. Elsewhere sRGB is right |
| **Sharpening**, **Turned photos** | For sRGB copies; the smaller copies have the sharpening above. *My own* takes radius, amount and threshold. *Upright*, for JPEG copies of photos that were JPEGs: for websites and picture frames that show portraits lying on their side |
| **Bits per colour**, **Compression**, **Small preview in the TIFF** | For TIFFs that come back. No preview: for programs that show it as a second page. The infrared page of a scan stays, and so does a small picture the file does not name as one (DxO) |
| **Show the command** | The lines that do the same in PowerShell, by the [scripts](python.md), with *Copy*. They hold only as long as the photos and folders stay as they are |

## How much of the computer to use

| Choice | What it is like |
|---|---|
| **Light** | Slower. The computer stays free for you |
| **Normal** | Fast, and the computer still responds |
| **Maximum** | Fastest. Everything else on the computer gets slow |

The files are the same with each. **You can change it while it runs,** on the page of the conversion: the priority changes at once, the number of photos with the next ones. That change is for this run only; what you choose before a run is remembered.

*Details* shows the two numbers behind a choice: how many **photos at a time**, and the **priority in Windows**. Change one, and the choice reads *Custom*. If the free memory or the drive does not hold so many photos, the program takes fewer and says so. [More of it in Settings](window.md#performance)

**Time and room.** On a computer with 16 cores, 31 TIFFs (mostly 24 to 45 megapixels, 16 bits) took one minute at 0.1 and three minutes without loss, checked, eight at a time. The panel estimates the size of the new files before you start and warns if the drive has too little room. TIFFs that come back need the most: up to 273 MB for 45 megapixels. The three choices, measured there in 45-megapixel TIFFs to checked masters: 12 a minute with *Light*, 25 with *Normal*, 26 with *Maximum*. A small computer gains more from *Maximum*. *Light* leaves other programs as smooth as if nothing were running; at *Normal*, one that works hard on the processor may stutter.

## While it runs, and after

You can go on looking at photos. *Pause* and *Stop* let the photos already begun finish first. After *Stop* the button becomes **Stop now**: it breaks off the photos at work, for example if one hangs. What is done stays; run it again for the rest. If the program itself was ended, *History* says how many photos were missing. If you close the window during a run, it asks.

![The end of a conversion: 52 photos, 83 % smaller, and one photo with something to know](images/convert_done.jpg)

At the end the window lists every photo that is not as you might expect:

| It says | It means |
|---|---|
| **could not be** converted | Something went wrong with this photo. The reason and the log are beside it. The original is untouched |
| **left alone, by JXL Photo's own rules** | No new file was made on purpose, because it would only be worse. Mostly a JPEG XL that was saved at the same or a higher distance before: a lower distance cannot bring quality back |
| **converted, with something to know** | The file is there, but could not hold everything, such as Photoshop layers |
| **left out** | A damaged file, one of a kind this task cannot take, or one that shares its name with another photo |
| **have a file of that name there already** | Nothing was replaced |
| **has a newer date than the file … that is there** | The file there may hold an older version, or another photo. Nothing was replaced. Choose another folder. For TIFFs, [Sync](window_sync.md) replaces such files, if it looks after this folder |
| **holds another photo, or another version** | The file there has the same name but is not this photo, as when a camera starts counting from 1 again. Nothing was replaced. Choose another folder |
| **do not say they were made from them** | Files of the right names are there, but from another place: often the photos were moved since. Nothing was replaced. If only the folder has another name or place now, [*Write down the new name*](window_sync.md#when-a-folder-gets-another-name) |
| **were broken off** | You pressed *Stop now*. The next run makes them |

What needs a look waits in [History](window.md#history) too, and a text file `jxlphoto_not_perfect.txt` in the new folder may hold it too; you can delete that. Keep your originals until you have opened some results in the programs you use, and keep a backup.

### Run it again

Running the same thing again is safe, also after a crash or a power cut. A new file gets its name only when it is whole, so nothing half made is taken for done. The next run makes what is missing, also a single page of a scan (*pages missing: only the missing ones are made*), checks packed JPEGs that were not checked yet, and clears away what was left of the cut one. After a power cut, open the last few new photos once.

### Two photos with one name

`a.tif` and `a.jpg` in one folder would both become `a.jxl`. The TIFF is made; the JPEG is listed and left out. To pack the JPEGs too, take the tick away from TIFF in *Photos*: alone, they get a folder of their own. Two photos of one name from different folders can only meet in *All in one folder*, or in the ways that join folders; then neither is made, and both are listed.

### More photos coming?

A line may ask *Will this folder get new photos, or photos exported again?* **Keep it up to date** hands the folder to [Sync](window_sync.md#start-with-a-folder-of-your-own), or makes a [list](window_lists.md) of it. The line is not there when some photos were left out, or when the folder is kept up to date already.

← [JXL Photo](../README.md) · [All pages](README.md) · [The window](window.md)

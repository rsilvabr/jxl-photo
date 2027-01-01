# Your first conversion

← [JXL Photo](../README.md) · [All pages](README.md)

*About ten minutes, with copies of a few photos.*

Nothing on this page changes, moves or deletes one of your photos. The program reads them and writes new files into a new folder.

## Before you begin

- Download, unzip and start the program: [the four steps](../README.md#download-and-first-start).
- Make a folder with **copies** of ten or twenty photos: TIFFs that your editor exported, JPEGs, or film scans. JXL Photo takes TIFF, JPEG, PNG and JPEG XL. It takes no RAW files.
- Two minutes first: [what to export, and which distance](two_choices.md).

## 1. Show it the photos

Drop the folder on the window. The tab *Photos* shows what was found: how many TIFFs, how many JPEGs, which colour profiles, how many film scans.

## 2. See what the quality costs

Click a photo. It opens in *Compare*, which converts this one photo for real and lays the result over the original. No file is changed.

You choose the quality with one number, the **distance**: how far the result may be from the original.

| Distance | A 45-megapixel photo | For |
|---|---|---|
| The TIFF itself | 273 MB | |
| 0 | 173 MB | Identical, every pixel |
| 0.1 | 31 MB | Masters: the files you keep. The program starts here |
| 1 | 5.5 MB | Copies to look at |

Press and hold the photo: the original shows while you hold, and the result comes back when you let go. (*Split* lays the two side by side, with a line to drag.) Then press *+2 stops* or *Shadows*: both get brighter in the same way, as in a hard edit, and you see what the compression did in the dark parts. At 0.1 a difference is hard to find even then. If you want more caution, take 0.05, or 0.

More about this tab: [Compare](window_compare.md).

## 3. Convert

Go to *Convert* and choose **Masters to keep**.

- The panel on the right says what will happen before anything starts: how many files, and into which folder. Usually that is a new folder beside yours, such as `Travel - JXL masters` beside `Travel` (JXL is short for JPEG XL).
- Press **Convert … photos**. In *Compare*, the button *Convert with 0.1* leads to the same place.
- *Check every file* is switched on: each JPEG XL made from a TIFF is opened again and compared with the TIFF.
- *Pause* and *Stop* let the photos already begun finish.

Three kinds of photo are kept without any loss, whatever distance you chose: film scans, JPEGs and PNGs, and 8-bit TIFFs (at 0.1 or lower). A JPEG is not made anew, only packed 12 to 20 % smaller, and the very same JPEG can come back.

**If you scan film,** look first at how many scans *Photos* counted. One that an editor saved again can pass for an ordinary photo: then take distance 0.

## 4. Read the end

When the run ends, the window lists every photo that is not as you might expect: one that could not be converted, one whose new file could not hold everything (Photoshop layers, for example), one that was left out. Each has its reason. What needs a look waits in *History* too.

If nothing is listed, there is nothing to do: *History* then says *Nothing is waiting for a look*.

## 5. Open the new files in your own programs

JPEG XL is still new, and this is the test that counts. Open a few of the new files where you look at photos: [which programs open them](../README.md#where-the-files-open). For small pictures in Windows Explorer, go to *Settings*, *Programs* and press *Turn on*.

## 6. Get one back

Drop the new folder on the window, go to *Convert*, choose **Get the TIFF back** and press **Make … TIFFs**. They go into a folder of their own again, such as `Travel - JXL masters - TIFFs`. You get a TIFF with the colour profile and the camera data of the master, and with its depth: 16 bits, or 8 if the photo had 8. Open it in your editor: this is the way back you will use when you want to edit a photo again.

## What next

| You want | Read |
|---|---|
| To know what can happen to your photos, and when the originals may go | [Your originals](your_originals.md) |
| A folder that gets new photos to stay up to date | [Sync](window_sync.md) |
| Light copies for the phone and the web | [Convert, *Smaller copies*](window_convert.md#smaller-copies) |
| To know why film scans are treated differently | [Film scans](film_scans.md) |
| Help, because something did not work | [When something goes wrong](troubleshooting.md) |

← [JXL Photo](../README.md) · [All pages](README.md)

# How your photos stay safe

← [JXL Photo](../README.md) · [All pages](README.md)

## In short

| What you do | What happens to your originals |
|---|---|
| **Photos, Compare** | They are only read |
| **Convert** | They are only read. The new files go into a new folder. A file that is already there is skipped, not replaced |
| **Sync** | They are only read. Sync does replace JPEG XL files it made earlier, when you export the same TIFF again (below) |
| **Free up space** | This is the one tab that moves originals out of your folders, and only when you press its button. You can put them back. Deleting them is a second step, a week later |
| ***Care of the archive*,** in *Settings* | They are not touched. After your yes it writes into finished JPEG XL files: [what](window.md#put-in-order) |

Nothing runs by itself, and your photos are not sent anywhere. Once a week the program asks GitHub for a new version; *Settings*, *Programs* switches that off.

Not in this table: the text menu that comes with the program (`jxl-photo-cui`) and the scripts can delete or replace originals when you tell them to: [their own pages](python.md) say how. And if you add the separate program photo-origin-tag, Sync can write one mark into exported photos, after a yes each time: [more](window_sync.md#the-origin-of-each-photo). Without it, Sync writes into no original.

## What a master keeps

A master is the JPEG XL file you keep as the best version of a photo.

- **It keeps** the picture at full size with up to 16 bits, the colour profile, the camera data, keywords, rating and captions.
- **At distance 0** every pixel is the same as in the TIFF. **At 0.1** the compression is lossy: the picture is not identical, and the difference is one you can look for yourself in *Compare* before you convert.
- **Film scans** are kept without loss, if the program recognises them. One that an editor saved again can pass for an ordinary photo: compare the count in *Photos*, and take distance 0 if one is missing.
- **Above 0.1** keep the originals for good. Up to 0.3 it is a lighter master, above that a copy.
- **It does not keep** Photoshop layers, the file's own date (the day the photo was taken stays in the camera data), and files that lie beside the photo, such as `.xmp`. The run lists a photo with layers or other data that cannot come along; the date and the files beside it are not mentioned.
- **From a phone:** the HDR part of a phone's JPEG is kept when the JPEG is packed whole. A phone photo with a long video in it is not packed, and stays as it is.
- **Not converted at all:** a TIFF with 10 or 12 bits, or with 1, 2 or 4. It is listed, and stays as it is.

**What the program adds to a new file.** A few notes of its own: the original colour profile, how and when the file was made, a mark by which it knows its own files again, and in some files a small picture for Windows Explorer. None of them names a folder, a file, a user or a computer in readable words. The mark is worked out from the photo's place and name: nobody can read them there, but an exact guess can be confirmed.

What your camera and your editor wrote is copied as it is, also serial numbers, your name and the place of the photo: if a file is to be shared, take those out in your editor's export. For the curious: [every field](metadata_written.md).

## How each new file is checked

With *Check every file*, which starts switched on, each JPEG XL made from a TIFF is opened again and compared with the TIFF.

- With lossless compression, every pixel must be the same.
- With lossy compression, it must be the same picture. This finds a black, cut or wrong picture. How good it looks, *Compare* shows.
- A packed JPEG is unpacked and compared with the JPEG byte by byte.
- A PNG gets no such check.

If the check fails, the window lists the photo, and the original is untouched. A new file made from a TIFF is removed. The new file of a packed JPEG stays, unproven: then keep the JPEG itself.

The check proves what is in the file. It cannot prove how your own programs show it. Open some of the new files there.

## Getting a photo back

Open the folder with the JPEG XL files in *Photos* and go to *Convert*. Both ways write new files, into a new folder beside, such as `Travel - JXL masters - TIFFs`.

- **Get the TIFF back** makes a TIFF with the pixels, the colour profile and the data of the master, in the master's own depth: 16 bits, or 8 if it had 8. From a master at distance 0 these are the original's pixels exactly. From a master at 0.1 they are close to the original's, not identical. It is a new TIFF, not the old file byte for byte.
- **Get the JPEG back** takes out the JPEG that was packed: the same file. Keep the small file `checksums.md5` beside the JPEG XL files, because it is the proof. Without it the JPEG still comes back, but the window calls it "unproven".

## If the power goes, or the program stops

A new file gets its name only when it is whole, so a half-made file is never taken for a finished one. Run the same thing again: it makes what is missing. After a power cut, open the last few new photos once.

## When Sync replaces a file

When you export a TIFF again, Sync replaces its older JPEG XL file, and the copy made from that, with new ones. The old ones do not go to the Recycle Bin. Your TIFF is only read.

One case to know: two photos with the same name are told apart by the moment they were taken. Many scans do not say that moment. Then the second photo can be taken for the first, and in Sync its file can replace the first one's. Give each roll of film its own folder.

## When may the originals go?

They never have to. A second copy of your photos that fits on another disk is already a gain.

If you need the room:

1. Copy the JPEG XL files to another disk.
2. Open some of them in the programs you use.
3. Let [Sync](window_sync.md) keep the folder up to date: *Free up space* offers only such folders.
4. In *Free up space*, press **Look**. It says which originals may leave and which stay, with the reason. Nothing is moved.
5. **Set aside** moves them into a folder `jxl-photo set aside` on the same drive. Right before a photo leaves, it is compared with its JPEG XL file once more.
6. **Put back** brings them to where they were, for as long as you have not deleted them.
7. Seven days later, **Delete for good…** appears. You type the number of photos. Only this step frees the room, and nothing brings those originals back: the JPEG XL files are what is left of them. Sooner than seven days it is offered only for photos whose JPEG XL files are in your photo-backup, as [Free up space](window_free_space.md#sooner-with-photo-backup) tells.

An original may leave only if its JPEG XL file can stand in for it: a master up to distance 0.1, or a JPEG packed without loss. If anything speaks against it, it stays. [All of it](window_free_space.md)

## Your photos do not depend on this program

JPEG XL is an open standard: other programs open the masters, and the free libjxl gives back the picture, or the packed JPEG.

From a lossy master, libjxl alone writes a general colour profile. The original one is in the file too, and with some scanner profiles only that one gives the right colours. With free tools you can make the TIFFs yourself: [how](without_jxl_photo.md).

## What is not known yet

This is a test version. Not tried so far: Windows 10 and network drives (a NAS). Which programs open the files: [the table](../README.md#where-the-files-open). Start with copies, and keep a backup.

← [JXL Photo](../README.md) · [All pages](README.md)

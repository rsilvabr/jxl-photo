# Free up space: taking originals out of the library

← [JXL Photo](../README.md) · [All pages](README.md) · [The window](window.md)

This tab moves originals that have a checked JPEG XL file out of your photo folders, into a folder of their own on the same drive.

- **Nothing happens by itself.** Nothing is moved or deleted until you press the button for it. No other tab does either.
- **You get all of it back** with *Put back*, as long as you have not deleted it.
- **Deleting for good is a second step,** a week later, and you type how many photos. Only that step frees the space, and nothing brings those originals back.

You don't have to do any of this. If the room is there, keep the originals.

## Before you start

- **Copy the JPEG XL files to another disk first.** After the second step they are all that is left of these photos.
- **Open some of them** in the programs you use.
- **The tab offers only folders that [Sync](window_sync.md) keeps up to date,** and only what keeps an original whole: masters of TIFFs up to distance 0.1, and JPEGs packed without loss.

## Set aside

![Free up space after a look: which originals may leave, with the proof, and which stay](images/free_space.jpg)

1. Tick the folders. To begin with, one is ticked.
2. **Look** finds out which originals may leave and which stay. Nothing is moved.
3. Read the answer. *May leave* says how many, and what was proven. *Stay* says how many, and why; *List the names* shows which. *Compare the hardest ones* opens the photos with a loss in [Compare](window_compare.md).
4. **Set aside** moves them. Right before a photo leaves, it is compared with its JPEG XL file. What does not pass stays, so fewer can go than the button said, never more.

Each photo is read whole, so many of them take a while. *Stop* finishes the photos in hand; the others stay where they are.

### What is proven

| Original | It may leave when |
|---|---|
| TIFF, master without loss | every pixel is the same |
| TIFF, master up to 0.1 | it is the same photo, with a tiny loss |
| JPEG | the very same file comes back, byte for byte |

An original stays when anything speaks against it: there is no JPEG XL file yet, or one for only some of its pages; the photo was changed since; it has something a JPEG XL file does not keep, such as layers; its folder was renamed after the conversion (*Write down the new name* there [puts that right](window_sync.md#when-a-folder-gets-another-name)); it is open in another program; or its JPEG XL file is damaged or can't be read. A master with a loss from before version 2.31.1 can't be proven either; made again, it can. Photos in a cloud folder (OneDrive, Dropbox, Google Drive) always stay, because taking them out would delete them in the cloud too.

### Where they go

Into a folder with the date and the time, at the top of the same drive. Below it, each photo keeps the path it had:

```
D:\jxl-photo set aside\2026-12-26 14-37\Photos\Travel\IMG_0218.tif
```

- For photos in your Windows user folder (`C:\Users\...`), `jxl-photo set aside` lies in there.
- **One press can make two folders,** for example when the minute turns over in between, or when the photos are on two drives. Both are listed.
- **Don't rename or move these folders,** and leave the small file `jxlphoto_set_aside.jsonl` in them. It is the list by which the photos find their way back. Without it you can still move them back by hand, because the path is there.
- **The photo folder may get another name meanwhile.** *Put back* goes by the old one: give the folder its old name back first, or that name is made again beside it. The JPEG XL files stay protected: a photo that comes back into the renamed folder and is edited does not replace one, unless a camera noted the same moment in both.
- JXL Photo passes over this folder when it looks for photos. **Versions before 3.0 don't know it:** don't let one run over the whole drive while photos lie there. A backup of the whole drive copies it too.
- **A folder whose name ends in `older JXLs, keep`** may lie there too. It holds no originals, but the older JPEG XL files of photos that were exported again. Only they still hold the earlier export, and the program never deletes them: keep the folder for as long as you may want that export back.

## Put back

*Already set aside* lists every dated folder. **Put back** brings its photos to where they were. No file is ever replaced: if there is one at the old place, the photo stays in the folder, and the page names it. A photo that you edited in there comes back as it is now, and is named too.

## Delete for good

1. Seven days after the last photo went into a folder, **Delete for good…** stands beside it. Until then the page says from which day and hour. If a folder holds both, TIFFs and JPEGs have a button each.
2. One question stands alone on the page: how many photos, how much room, and what stays. The originals don't come back, not from the Recycle Bin either.
3. **Type the number of photos** and press the red button *Delete for good*. Enter does not press it.

Right before, each photo is compared with its JPEG XL file once more. What does not pass stays in the folder, for example when the JPEG XL file is gone or was changed. A rating given to it since is enough for that.

- **Deleting them yourself in Explorer** frees the space too, but then nothing is compared first. Delete no folder with `older JXLs, keep` in its name, and leave the small file `jxlphoto_set_aside.jsonl` in the dated folder: by it the program knows that the JPEG XL files in your library may be all that is left of these photos.
- **If your scanner counts from 0001 again,** a new scan can get the name of one that is gone. It is not converted over the older one's JPEG XL file: both stay, and the photo is named. Give the new scans other names, or a folder of their own.

### Sooner, with photo-backup

If you use [photo-backup](https://github.com/rsilvabr/photo-backup), choose its folder below the list, with *Choose the folder of the backup*. Photos whose JPEG XL files are in it can then be deleted before the seven days are over. Each copy is read whole and compared first, which can take long. The backup counts only when it is on another disk of this computer. On the same disk, on a network drive, or where Windows does not say which disk it is, nothing opens before the seven days.

## If it is interrupted

If the program ended in the middle, open the tab again: it says how far it came. A photo that was being moved is whole in one of its two places. Of a photo that was being deleted in that very moment it may say that *it can't be told*. [History](window.md#history) keeps every time you set aside, put back or deleted.

← [JXL Photo](../README.md) · [All pages](README.md) · [The window](window.md)

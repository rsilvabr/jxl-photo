# Sync: keeping a library in step

← [JXL Photo](../README.md) · [All pages](README.md) · [The window](window.md)

Sync is for folders that change: new photos, or photos exported again. To convert a folder once, use [Convert](window_convert.md).

## What it is for

You export new TIFFs, or export an old one again. The JPEG XL files made from them, and the copies made from those, are then out of date. Sync finds what is new since the last time and makes only that.

## Start with a folder of your own

![The first routine: from which folder, what to make, and where to](images/sync_start.jpg)

Open *Sync*. The first page asks three things; the answers together are called a **routine**. For a second folder, choose *Keep another folder up to date*.

1. **From:** the folder with the photos, with all its subfolders. The page counts what is in it. Only TIFFs and JPEGs count here.
2. **What to make:** masters from the TIFFs, JPEGs packed whole, smaller copies for the phone. Take the tick away from what you do not want. JPEGs that Convert has packed already are not packed twice: new ones go beside them. If all of them lie packed in another folder, that part starts without a tick, and the page says where.
3. **Where to:** each kind gets a new folder of its own, beside the photos or in another place.

**See what there is to do** makes the routine and looks. No photo is converted yet. Then *Bring up to date* makes the files, now and whenever you come back.

Convert can hand a folder over too: after masters or packed JPEGs it asks *Will this folder get new photos, or photos exported again?* With *Keep it up to date* the page opens filled in, and the folder that is already there goes on being filled.

From a shortcut or another program, `jxl-photo.exe "E:\Photos\Travel" --page=sync` opens the window here, at the routine of that folder, or with this page filled in when it has none.

A routine cannot be edited. To change it, choose *Forget this routine (the photos stay)* and make it again. Masters that are there keep the distance they were made with. For several folders in one job, *Several folders? Make a list* leads to [Lists](window_lists.md).

## Two steps, always in this order

![After the look: a card for each step, with how many photos it would make](images/sync_look.jpg)

1. **See what is new** only looks. No photo is written. It offers two ways:
   - *Quick, only by date* reads names and dates. It says what seems new or exported again.
   - *Complete, opens the photos* counts what a run would really make. On a large library this takes some minutes. Copies of masters that are not made yet are counted after the masters.
2. **Bring up to date** makes the files. It starts only after a complete look, and it asks first, with the numbers. If something changed since the look, it stops and says what. If more than half of the JPEG XL files that are there would be replaced, it asks for a yes of its own.

## What happens to your files

- **The originals are only read,** unless you have added [photo-origin-tag](#the-origin-of-each-photo) and said yes to it. Only the tab [Free up space](window_free_space.md) takes any out of the library.
- **A TIFF exported again:** its older JPEG XL file, and the copy made from that, are **replaced** by new ones. The old ones do not go to the recycle bin.
- **A JPEG exported again** does not replace its packed file by itself: that one still gives back the JPEG before it. It is listed as needing a look.
  - A routine made here then offers **Make these again…**. It compares them first and says how many can be made anew, how large the older ones are, and which photos stay and why: another time, another size, another picture. It also says what else of this folder is made along: photos without a packed file, and JPEGs that only have a new date. Then it asks. If a folder may have another name now, answer that first.
  - After your yes the older files lie whole in [`jxl-photo set aside`](window_free_space.md#where-they-go). Your backup keeps them only if you add that folder. The program never deletes them.
  - The yes is for these photos, this once. The next time you export some again, Sync asks again.
- **A file that was not made here is not replaced** by a routine or by a list made here. That part does not start, and the window names the file.
- **A folder with another name** is known again ([below](#when-a-folder-gets-another-name)). Another photo that only has the same name is not converted, and listed: give it another name.
- **An original that is gone** changes nothing: what was made from it stays.
- *Stop* lets the photos already begun finish and puts them in their folders. *Stop now* ends at once. No photo is left half made, and the next run does the rest.
- Only one run at a time. While it works, do not start JXL Photo elsewhere on the same library.
- Photos that need a look are listed at the end and stay in [History](window.md#history) until a later run makes them.

**While it runs** you can choose under *How much of the computer to use* between *Light* and *Normal*. *Light* leaves the computer free for you. It holds at once and for this run only.

## When a folder gets another name

You rename an event, say `Alps` to `Alps 2026`, in Explorer or in your photo program. What happens depends on where its JPEG XL files lie.

![Sync asks whether the folder Coast is now called Coast 2026, with a button that gives its JXL folder the new name](images/event.jpg)

- **In folders of their own,** as a routine makes them: those still have the old name. Without an answer all photos of the event are made again, and the old files stay beside them. So Sync asks after a look, and again before a run: *Is “Alps” now called “Alps 2026”?*
  - *Give the JXL folder the new name* compares each photo with its file, renames the folders, and notes the new place in the masters and their copies. The pictures stay as they are. Where a photo was saved again since, its older file goes whole into [`jxl-photo set aside`](window_free_space.md#where-they-go), and Sync makes the new one.
  - *They are other photos*: this is not asked again, and they get files of their own.
  - A name that can't be offered is named too, mostly with what you can do. So it is when originals of that event left with *Free up space*, when a folder with the new name is there already, or when too few of its photos are left to be sure.
- **With the photos, or all in one folder:** nothing is made again. The window says how many photos were skipped although their files were made when the folder had another name, and that one file of a folder was compared ([how](behavior_and_limitations.md#whose-file-is-that-before-a-photo-is-skipped)).

**Write down the new name** stands there, in *Free up space* and in *Convert*, where masters note another folder than the one their photos are in now. It reads each photo, and writes the new place only into masters that were made from exactly that file. The picture and the date do not change. After it *Free up space* can take these photos, and *Convert* counts them as there already. A backup sees such masters as changed: it copies them once more, or asks.

## Folders on and off

![A list opened in Sync: twelve folders, three of them switched off, and what is new in each](images/sync_list.jpg)

Each card has a switch. What is off is not touched, and it stays off until you switch it on again, also when the folder gets another name on the same drive.

- **A card with several folders** opens, and each folder has its own switch.
- **Steps or Folders,** where several jobs share a folder: the same list, seen by job or by place. In *Folders* one switch turns off everything about a folder, and *Only this one* turns off all others.
- **The two small buttons** of a row open its photos in *Photos*, or its folder in Explorer.

If the masters of a folder are off, its copies can only be made from the masters that are there; the window says so.

## In which order

Sync does one step after the other. Another order changes when each thing is made, not what comes out.

- **Steps:** *Change the order* shows them as a list. Drag one to another place, or use its arrows (on the keyboard: Alt and an arrow). In a card that is open, the folders of a list can be moved in the same way.
- **Folder by folder:** in the view *Folders*, beside *Run*. All steps of the first folder come first, then all steps of the next. One folder is ready sooner; the whole takes longer, because each step starts once for each folder.
- **Some places are refused, with the reason.** Copies come after the masters they are made from. Two steps that write into the same folder keep their order, because another one could change which file stays. The same holds when the program can't tell whether one needs the other.

*Back to the usual order* takes a change back. Your lists and the steps file are never changed by this.

## The origin of each photo

This part is only for those who use **photo-origin-tag**, a program of its own that writes into an exported photo what it was made from: RAW, JPEG or TIFF. It does not come with JXL Photo. Whoever has not added it sees nothing of it, and Sync then writes into no original.

Point to its file in *Settings*, *Programs*, *Optional programs*. After the next complete look Sync shows a card **ORIGIN** with what there is to mark. It serves only photos in a folder `_EXPORT`: TIFFs, and JPEGs in `JPG_only`.

- **It asks every time.** Before a run stands *Write the origin into 40 TIFFs*, with an empty tick. Without your tick none of these files is touched, and their JPEG XL files are made without the origin.
- **What changes is the mark.** Nothing else in the photo does. The file gets a new date, and what Windows notes beside it (hidden, rights, comments) may be lost.
- **Photos that have their JPEG XL file already stay as they are,** because the mark would make it be made again. An option beside the program's name includes such TIFFs; for a whole library that can take a day. A packed JPEG is never marked.
- **If it can't be told** whether a photo has one, for example because that disk is not connected, the photo stays as it is, and the card names the disk. Connect it and look again.
- **If a file could not be marked,** the run waits: *Which, and why* names it, and you go on or stop there.

In which folders JPEG XL files were made is kept in `jxl_places.json`, beside the window's settings. Clearing the history does not touch it.

## Links to other folders

A step that takes only what lies in the folders `_EXPORT` (modes 6 and 7) goes through no link made with `mklink`, such as a year that lies on another disk. The look counts such links, and after a run the window says how many photos stayed out. The log names each link and what to do. Mostly it is this: add the link itself as a folder of its own. The step for the library goes on counting the link until it is left out, in the file `.jxl_photo_links.json` ([the rule](modes.md#modes-6-and-7)).

## What the quick look does not see

It opens no photo. So only the complete look finds a changed setting, the later pages of a TIFF, a photo exported again without any change, and what JXL Photo leaves out on purpose. Neither look sees a photo that was changed but kept its old date, or a JPEG XL file that is damaged.

## Presets you already have

A **preset** is a job saved under a name in the menu (`jxl-photo-cui`), such as "TIFFs become masters". It can go through a whole list of folders, each with its **mode**: the rule that says where the new files go. All modes, 0 to 8, work here. [All of them in one picture](modes.md)

- **Presets of the menu that comes with the program** appear here by themselves. Their folder lists can be seen and changed in [Lists](window_lists.md). At first Sync only looks at them. *Let it run from here* allows one to run.
- **Your own copy of the scripts:** choose its folder in *Settings*, *Sync*. Routines, and turning single folders off, need version 3.0.0 or later there.
- <a id="by-a-schedule"></a>**The other way round:** a routine made here is a preset too. The menu shows it, and [a scheduled task](automation.md#scheduling-on-windows) can run it: `jxl-photo.exe --run-preset "Travel - JXL masters"`.

The window never starts a preset that deletes or moves originals, or that replaces photos in their own place.

If a program writes the folder list, a switch stands for a whole event: the folder that holds both the photos and what is made from them.

### The steps file

For your own copy of the scripts, a file `today_steps.json` in its folder can say which presets run, and in which order. Then *Let it run from here* is not needed. An example comes with the program, in the folder `example`.

```json
{
  "schema": 1,
  "steps": [
    {"preset": "MASTERS"},
    {"preset": "PHONE", "first": {"program": "my_list.py", "word": "phone", "nothing": 3}}
  ]
}
```

| Word | What it says |
|---|---|
| `schema` | Always 1 |
| `steps` | The presets, in order. One that makes copies comes after the one that makes their masters |
| `preset` | The name, exactly as in the menu |
| `first` | Only if needed: a Python program of your own that runs before this step, for example to write its folder list |
| `program`, `word` | Its file name, in the same folder, and the one word it is started with |
| `nothing` | The exit code, 3 to 125, with which it says that there is nothing to do |

The window asks before it starts such a program for the first time, and again whenever the file has changed. One mistake in the steps file, and Sync only looks; it names the line.

← [JXL Photo](../README.md) · [All pages](README.md) · [The window](window.md)

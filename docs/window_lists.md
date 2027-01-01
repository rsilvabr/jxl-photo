# Lists: several folders in one job

← [JXL Photo](../README.md) · [All pages](README.md) · [The window](window.md)

You need this page only if several folders are to be kept up to date together, or if each wants its new files in another place. For one folder, [Convert](window_convert.md) or a routine in [Sync](window_sync.md) is enough.

A **folder list** is one kind of work for several folders, for example masters from `2024`, `2025` and `2026`. Each folder is a line, with its own rule for where the new files go. The list is saved under a name, and [Sync](window_sync.md) makes only what is new in each folder.

## Make a list

![A new list with three folders; one is opened and shows its ways](images/lists.jpg)

1. Open *Lists* (and *New list*, if there are some already). Drop the folders of your photos on the page, or use *Choose folders*. *One line for each folder inside…* makes a line of every folder with photos inside a larger one.
2. **What to do** holds for the whole list: masters from TIFFs, JPEGs packed whole, copies, or the TIFFs or JPEGs back. A list of copies reads JPEG XL files, so make the list of the masters first.
3. Go through the lines. Each says how many photos it takes and where their files go. Rest the pointer on one, and the panel shows its folders and what comes new. Click it to change it.
4. **Save and see what there is to do** saves the list, goes to Sync and looks. Nothing is converted before you press *Bring up to date* there. *Only save* does no more than that.

If you close the window with a list that is not saved, it is there again the next time.

## Where the files of each line go

The ways are [those of Convert](window_convert.md#where-the-new-files-go). The program proposes one: that of the other lines, the export folders if the photos are in such folders, or else a new folder beside.

- **Use this way in all** gives the way of one line to all others. Folders in which it would take no photo stay as they are, and are named.
- **Several lines at once:** tick them (with Shift for a whole row), then choose. *Undo* takes the last change back.
- **More:** leaves out folders with certain names inside this one.
- **Take out of the list:** no photo and no file is touched.

A new line gets a new folder that nobody uses yet. If the usual name is taken, it gets another one, and the page says so. If a line can't stay as it is, for example because its folder lies inside another one of the list, the reason stands below it, and the list is saved only when that is put right.

## What a line says

| It says | It means |
|---|---|
| **36 of 82** | This way takes 36 of the photos. The panel says why the others are left out |
| **off** | It is switched off in [Sync](window_sync.md#folders-on-and-off), and changing it here does not turn it on. Only the switch there does |
| **not here now** | The folder or its drive is away. The line stays; its photos are made when it is back |
| **not counted** | The list was only opened. Rest the pointer on the line to count it |

In the panel, *12 are there already* means that so many files lie where this line puts them, and they are not made again.

A folder that is new in the list, or goes another way now, is looked at more closely. If a file there does not say from which photo it was made, the panel says *have a file of the same name there already, and it can't be told whose it is*. Such photos do not count as done. Look at the files, or choose another folder for this line.

## Lists you have already

*Lists* begins with a table of all lists: those made here, and those of the menu ([what such a file looks like](README_manifest.md)).

- **Made here:** *Change the list* opens it. *Forget this list* takes it away; the photos and the JPEG XL files stay.
- **A file of yours,** made in the menu or in Excel, is only shown at first. *Change the list* asks once for each file. After your yes, a dated copy is put beside the file, and only the lines you change are written.
- **Written by a program:** only shown, because the program would write over your change. *Save as another list* makes one of your own from it.
- **A list that deletes, moves or replaces photos** is only shown. It is changed and run from the menu.
- **More than 2,000 folders:** only shown. Change it in the menu or in Excel.

## Another distance, or copies

**Once a list has made files, its distance, size and the like stay,** so that one folder never holds files of two kinds. For another distance choose **Save as another list**: the same folders, with new folders for the new files. A line that writes into the photos' own folders has to get a new folder first, and the page says which.

**Make copies of these masters** begins a list that reads what a list of masters makes, for example smaller copies for the phone.

## What happens to your files

- **The originals are only read.**
- **A TIFF exported again:** its JPEG XL file is replaced by the new one, as in a routine of Sync. A packed JPEG is never replaced.
- **A file that was not made here is not replaced.** That list does not start, and the window names the file.

← [JXL Photo](../README.md) · [All pages](README.md) · [The window](window.md)

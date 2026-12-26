JXL Photo

Double-click {WINDOW}.exe. Nothing has to be installed.
You can also drop photos or a folder on it.

Converting, comparing and syncing never change, move or delete an original: your
photos are only read. What you convert goes to the folder it names before it starts.
Only the page "Free up space" takes originals out of your library. It compares each
photo with its JXL, then sets the original aside in a folder on the same drive, and
you can put it back. Deleting for good is a second step, a week later or once the JXL
is in your photo-backup, and you type how many photos.

"Sync" is for a folder that grows. Choose it, and what to make of its TIFFs and
JPEGs: each kind gets a new folder of its own. Sync shows what is new and, when
you say so, makes only that. When you export a TIFF
again, its old JXL is replaced by the new one. The originals are only read.

If you use JXL Photo with presets already, Sync shows them too, and what each
would do now. One runs from here once you let it, or by a file today_steps.json
in your JXL Photo folder (there is one in the folder example).

"Settings" explains each choice in a sentence. One of them is where the program
puts files it needs only for a moment: by default in the folder below, or in one
you choose, for example on a faster drive. It empties only what it made itself.
Another one switches on small pictures of JXLs in Windows Explorer.

Once a week the program asks GitHub whether there is a new version. It sends
nothing about you, this computer or your photos, and downloads nothing. You can
switch that off in "Settings", "Programs". The same page lets you use another
version of the programs that come with it; most people never need that.


The menu, and commands

{MENU}.exe is JXL Photo's menu, in a console. It can do more than the
window, also delete originals after its checks, when you tell it to.

If you had jxl-photo.exe up to version 2: that was this menu. {WINDOW}.exe still
answers all its commands as before, so scheduled tasks, scripts, .bat files and
other programs need no change:

    {WINDOW}.exe --run-preset "MY PRESET"
    {WINDOW}.exe encode "F:\Photos" --mode 6       (also decode, recompress, transcode)

Two things are different:
- A shortcut or a task that runs a command shows no console on Windows 11 24H2
  and later. To watch it or to answer it, name {MENU}.exe there.
- A Python script of your own in the folder "scripts" is not run any more. Start it
  with a Python of your own, from another folder.

If you open the window from a prompt, the prompt waits until it is closed ("start
{WINDOW}.exe" does not wait). Closing the prompt does not close the window.


Where things are

Settings, history, logs and temporary files of the window: %LOCALAPPDATA%\jxl-photo-gui
Presets and settings of the menu: .jxl_tools_config.json in your user folder
Logs of the menu and its commands: %LOCALAPPDATA%\jxl-photo\Logs
Folder lists you make in the menu: scripts\manifests, in this folder

To update, copy what is IN the new folder jxl-photo over what is in the old one, so
that {WINDOW}.exe replaces {WINDOW}.exe. The folder may have another name (up to
version 2: jxl-photo-2.31.2-exe1-x64, for one). Unzipping there makes a folder in the
folder, and your tasks go on with the old program.
To remove the program: switch off the small pictures in Explorer in "Settings", if
you use them, then delete this folder and the two in %LOCALAPPDATA%.

The window is drawn by Microsoft Edge WebView2, a part of Windows 11.
licenses\ holds the licences of everything in here.

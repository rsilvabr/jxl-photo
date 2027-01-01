# When something goes wrong

← [JXL Photo](../README.md) · [All pages](README.md)

*This page is about the window. Messages of the menu and the scripts, which are written `like this`, have [a page of their own](messages.md).*

Find what you see below. In each case the page says whether your photos are affected.

## The program does not start

**A blue page says "Windows protected your PC".**
Windows does not know the program yet, and it is not signed. Click **More info**, then **Run anyway** ([why, and how to check the file first](window.md#windows-protected-your-pc)).

**"Smart App Control blocked an app that may be unsafe".**
This part of Windows 11 stops every program without a digital signature, and has no "Run anyway" ([what you can do](window.md#windows-protected-your-pc)).

**Nothing happens, or a file is said to be missing.**
Perhaps it was started from inside the zip. The program needs the files beside it: right-click the zip, choose **Extract All**, and start `jxl-photo` in the new folder. Do not move the program alone to another place; make a shortcut to it instead.

**It was there, and now it is gone, or Windows says it cannot be opened.**
An antivirus program may have put it away. Some of them distrust programs that are not signed. Look in its list of blocked files, put the file back, and allow the program's folder. If you are not sure about the file, [compare its fingerprint](window.md#check-your-download) first.

**It opens in a window of Edge.**
Microsoft Edge WebView2, a part of Windows 11, is missing or does not work. Everything works there too, only dropping files from the desktop does not. Windows Update usually installs it; Microsoft also offers it as "WebView2 Runtime".

**"The photo can't be drawn: this window has no graphics acceleration (WebGL 2)".**
Compare draws the photo with the graphics card. First try a newer driver for it. Convert works without.

**It still does not start.**
Please [tell me](https://github.com/rsilvabr/jxl-photo/issues), with what you see. If there is one, look at the newest file in `%LOCALAPPDATA%\jxl-photo-gui\Logs` first.

## A conversion ended with photos on its list

The list at the end names every photo that is not as you might expect; what needs a look waits in *History* too. In none of these cases was an original changed.

| The window says | What it means | What to do |
|---|---|---|
| **could not be converted** | Something went wrong with this photo. The reason is beside it | Read the reason. In *History* the photo waits under *Run again* if another run may help: *Do it again*, beside that run, opens the same photos in *Convert* with the same choices |
| **converted, with something to know** | The new file is there, but could not hold everything, such as Photoshop layers | Keep the original of this photo |
| **left alone, by JXL Photo's own rules** | A new file would only be worse, so none was made | Nothing |
| **left out** | A damaged file, a kind this task cannot take, or two photos that would get one name | The first two wait in *History*, under *Look at the photo*. For two of one name, see below |
| **have a file of that name there already** | Nothing was replaced | Nothing, if the file there is the one you want. Otherwise choose another folder |
| **has a newer date than the file … that is there** | You saved or exported the photo again, or it is another photo. Nothing was replaced | Choose another folder, or let [Sync](window_sync.md) look after this one |
| **holds another photo, or another version** | The file there has the same name but is not this photo, as when a camera starts counting from 1 again | Choose another folder |
| **do not say they were made from them** | Files of the right names are there, but made from photos in another place. Often the folder was moved or renamed since | [*Write down the new name*](window_sync.md#when-a-folder-gets-another-name). Else choose another folder |
| **were broken off** | You pressed *Stop now* | Run it again |

**Two photos with one name.** `a.tif` and `a.jpg` in one folder would both become `a.jxl`. The TIFF is made and the JPEG is listed. To pack the JPEGs too, take the tick away from TIFF in *Photos* and convert again: alone, they get a folder of their own.

## It stopped in the middle

Run the same thing again. A new file gets its name only when it is whole, so what is done is skipped and what is missing is made. After a power cut, open the last few new photos once.

## The drive is full

The window says which drive. What was converted so far is whole.

- **The drive where the new photos go:** make room there, or choose another folder in *Convert*, and convert again. What is done is skipped.
- **The drive for files needed only for a moment:** choose another place in *Settings*, *Working folder*. It needs a drive of this computer with at least 2 GB free.

Converting never frees room by itself, because the originals stay. That is what [Free up space](window_free_space.md) is for.

## The computer is slow, or a photo does not end

- **Slow:** choose *Light* under *How much of the computer to use*. You can do that while it runs.
- **A photo does not end after *Stop*:** press *Stop now*, which takes the place of *Stop*. The next run makes that photo.

## A photo looks wrong in another program

<a id="viewers"></a><a id="colours-look-wrong"></a>
In most such cases the file is right and the other program shows it differently. To find out, use *Get the TIFF back* and open that TIFF in your editor. If the TIFF is right, so is the file.

| You see | Why, and what to do |
|---|---|
| Small pictures in Windows Explorer are slow or pale | Explorer does not handle the colours. *Settings*, *Programs*, *Turn on* brings a better way |
| IrfanView shows wrong colours on a calibrated monitor | An older JPEG XL plugin. Get the newest one from IrfanView's site |
| Strong colours look a little dull in IrfanView or XnView MP | These viewers show less than the file holds. The TIFF that comes back has the full colours |
| A film scan has other colours in a viewer | Some scanner profiles cannot be shown from the JPEG XL file itself. The TIFF that comes back is right |
| XnView MP names the profile "sRGB" | Only the label is wrong |
| Lightroom Classic does not open a TIFF that came back | Reported for some of its versions, with TIFFs compressed as ZIP. Make it again with *More options*, *Compression in the TIFF*, LZW or None: the picture is the same |

If a photo looks **strongly** washed out everywhere, that is not one of these. Please report it. Each of these at length, with the commands to check a file: [viewers](messages.md#viewers) and [colours](messages.md#colours-look-wrong).

## Sync or Free up space left something as it was

- **Sync would replace a file that was not made here:** that part does not start, and the window names the file. Nothing was replaced. Move or rename that file, then look again.
- **Sync lists a photo that only has the name of another:** it is not converted. Give it another name.
- **A JPEG exported again** does not replace its packed file by itself. It is listed as needing a look. A routine made in the window then offers *Make these again…*.
- **Free up space kept an original:** it stays whenever something speaks against it. *List the names* says why for each. [The reasons](window_free_space.md#what-is-proven)

## Messages of the menu and the scripts

These were on this page once and have [a page of their own](messages.md) now: <a id="a-file-was-refused"></a>[a file was refused](messages.md#a-file-was-refused) · <a id="a-file-was-kept"></a>[a file was kept](messages.md#a-file-was-kept) · <a id="metadata-check-n-differences-in-the-log"></a>[metadata differences](messages.md#metadata-check-n-differences-in-the-log) · <a id="errors-at-the-start-of-a-run"></a>[errors at the start of a run](messages.md#errors-at-the-start-of-a-run) · <a id="a-run-seems-stuck-or-slow"></a>[a run that seems stuck or slow](messages.md#a-run-seems-stuck-or-slow) · <a id="skipped-when-you-wanted-it-redone"></a>[skipped when you wanted it redone](messages.md#skipped-when-you-wanted-it-redone) · <a id="jpeg-archives"></a>[JPEG archives](messages.md#jpeg-archives) · <a id="installation"></a>[installation](messages.md#installation).

## Still stuck

Please [open an issue](https://github.com/rsilvabr/jxl-photo/issues) and say what you see. *Settings*, *Logs and data* opens the folder with the logs: the newest file there helps.

← [JXL Photo](../README.md) · [All pages](README.md)

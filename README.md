# TechniSat Recording Copy Tool (unofficial)

[Deutsche Version](README.de.md)

A small Windows program that copies recordings from a **TechniSat DIGIT ISIO STC+** (and probably similar TechniSat receivers with a USB hard disk) to your PC over the network, and deletes recordings on the receiver. It is an independent alternative to *Mediaport*, which crashes frequently on recent Windows versions, at least for me. The interface is available in **German and English** (switch with the button at the top right).

> **Note:** This is not a TechniSat product and has no connection to TechniSat Digital GmbH. The network protocol was reconstructed from a capture of the traffic between Mediaport and my own receiver. There is no official documentation. Use at your own risk.

---

## 1. Requirements

| What | Details |
|---|---|
| Operating system | Windows 10 or 11 (the interface is designed for it). The copy function and command line may also run on Linux or macOS thanks to Python; this is **untested**. |
| Python | Version 3.9 or newer. Developed and tested with Python 3.12. Tick "Add python.exe to PATH" during installation. The standard installation includes `tkinter` (the interface); no other packages are needed. |
| Network | PC and receiver on the same home network (LAN or Wi-Fi). The receiver's IP address is shown in its network settings. |
| Receiver | TechniSat DIGIT ISIO STC+ with a USB hard disk containing a `recordings` folder. Other models or other external disks are **untested**. |
| Firewall | Outgoing TCP connections to port **2376** of the receiver must be allowed (Windows normally allows this). |
| Mediaport | Should **not run at the same time** (check in Task Manager that no Mediaport process is still open). |
| Disk space | Recordings are large (roughly 1 to 5 GB per hour). The program warns when free space gets low. |

## 2. Installation and start

1. Put `Receiver-Media-Manager.pyw` in any folder, e.g. `C:\Tools\Receiver-Media-Manager\`.
2. Double-click the file (no console window opens), or in a command prompt:
   ```
   cd C:\Tools\Receiver-Media-Manager
   python Receiver-Media-Manager.pyw
   ```
3. On first start, enter the **receiver's IP address** at the top. The IP address and target folder are remembered afterwards (in `%USERPROFILE%\.Receiver-Media-Manager.json`).

The `.pyw` extension prevents a black console window from opening on double-click. If you prefer a normal `.py` file, simply rename it; behavior stays the same. If something goes wrong at startup (e.g. `tkinter` missing), no message appears without a console. In that case start it once from a command prompt with `python Receiver-Media-Manager.pyw`.

The default target folder is `Videos\Receiver-Media-Manager Recordings` in your user folder. You can change it in the program ("Change…") or in the script (`DEFAULT_TARGET`). `DEFAULT_IP` is empty by default and can be set in the script if you like.

## 3. Usage

**Language and appearance:** The button at the top right ("English" / "Deutsch") switches the language, "Light / Dark" the color scheme. Both are remembered. By default the language follows the Windows display language.

**Connecting:** If an IP address is already saved at startup, the program connects automatically. A progress bar and a countdown show how long the connection attempt will continue. Otherwise enter the IP and click *Connect*. Once connected, the button shows "Connected", the receiver name and disk name appear at the top, and the list shows all recordings.

**List:** Click a column header to sort (the arrow shows the direction). The *Search* field filters recordings by title. Ctrl+A selects all visible recordings; Ctrl+click or Shift+click selects several individually.

| Column | Meaning |
|---|---|
| Title | Name of the recording (first program) |
| Recorded | Start of the recording |
| Size | Size of the film and marker file on the receiver |
| ID | The receiver's internal number; it is reused after deleting |

**Copy** (blue, bottom right): select recordings, check the target folder, click *Copy*. Progress and speed are shown at the bottom. *Cancel* stops the process (partially copied files are removed). If *Skip already copied* is on, recordings that are already complete in the target folder are skipped.

**Delete** (red outline, bottom left): select recordings, click *Delete*. A prompt shows title, time and size ("No" is preselected). If no complete copy of a recording was found in the target folder, there is a clear warning and a second confirmation. **Deleted recordings are gone for good.** The program re-reads the list right before deleting and finds the recording by title, time and size, not just by ID.

**Connection:** If the connection is lost, the program reconnects automatically on the next copy or delete. Your selection is kept.

## 4. What is created in the target folder?

One folder per recording with title and recording time, e.g.:

```
D:\Recordings\
└── Example film 01.01.2026 20_15_00\
    ├── Example film.ts      the film (MPEG transport stream)
    ├── Example film.DESC    program information from the receiver (raw data)
    └── Example film.MKS     markers from the receiver (raw data)
```

Characters not allowed in Windows names (e.g. `:`) are replaced by `_`. Folder names do not depend on the interface language.

## 5. Settings in the script

At the top of `Receiver-Media-Manager.pyw`:

| Setting | Meaning |
|---|---|
| `DEFAULT_IP`, `DEFAULT_TARGET` | Defaults for IP address (empty) and target folder (`Videos\Receiver-Media-Manager Recordings`) |
| `FOLDER_NAME`, `FILE_NAME`, `EXTENSIONS` | Structure of folder and file names |
| `THEME` | `"auto"`, `"hell"` (light) or `"dunkel"` (dark) |
| `LANGUAGE` | `"auto"`, `"de"` or `"en"` |

## 6. Command line

```
python Receiver-Media-Manager.pyw --list --ip 192.168.1.50                  list recordings
python Receiver-Media-Manager.pyw --copy 40 --target D:\Recordings          copy the recording with ID 40
python Receiver-Media-Manager.pyw --delete 40                               delete a recording (with confirmation)
python Receiver-Media-Manager.pyw --lang en ...                             choose the message language
```

The older German switches `--liste`, `--kopiere`, `--loesche` and `--ziel` still work.

## 7. Troubleshooting

The program writes a log to `Receiver-Media-Manager.log` (the name follows the script name; the file is next to the script; in your user folder `%USERPROFILE%` if that folder is not writable; error messages in the program also show the exact path). The file stays small: at about 0.5 MB it is rotated, keeping at most two older copies (`.log.1`, `.log.2`). Please look at this file first if something goes wrong. It contains technical data (e.g. the IP address and recording titles), so check it before sharing.

| Message / problem | Possible cause and remedy |
|---|---|
| List does not load, copy or delete fails | While the receiver is recording, access can be delayed or blocked. End the recording or wait, then reconnect. |
| "Timeout while waiting for the recorder" | Mediaport is still running (check Task Manager) or the receiver is connected elsewhere. Close all other programs and reconnect. Also check the IP address. |
| "The recorder closed the connection" | Reconnect. If that does not help, switch the receiver off and on briefly. |
| Empty list or "No recordings folder" | The disk has no `recordings` folder. |
| Disk changed | Click *Connect* so the drives are re-read. The first drive with a `recordings` folder is used. |
| Film stutters at the start | Normal for short excerpts, because they were cut in the middle of the picture sequence. |

## 8. Known limitations

- Only one drive is shown (the first one with a `recordings` folder).
- An interrupted copy cannot be resumed.
- The protocol was only observed, not documented. New receiver firmware may change the behavior.
- Copy-protected (encrypted) broadcasts are **not** decrypted. The program copies the data exactly as the receiver delivers it.
- The `DESC` file contains additional information about the recording. It is copied unchanged as a raw file and neither decrypted nor evaluated.

## 9. Support

If you find this tool useful, you can [support its development](https://buymeacoffee.com/blade_1981). This is voluntary and does not entitle you to any services or support.

## 10. License and legal

### License

This project is licensed under the **[PolyForm Noncommercial License 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0)**. The binding license text is in the file [`LICENSE`](LICENSE). The following summary is not binding:

- Private and noncommercial use, including adapting it for your own use, is permitted.
- Sharing it, or sharing modified versions, is permitted under noncommercial terms, provided you pass on the license text (or its link) and the `Required Notice:` line from the `LICENSE` file.
- Any commercial use requires my prior written consent. Please contact me via my GitHub profile.

Note: This license is not an open-source license as recognized by the Open Source Initiative. The source code is publicly viewable, but the project is not "open source" in the strict sense.

### Disclaimer

Use of the program is at your own risk. No warranty is given for freedom from errors or uninterrupted operation (see also the "No Liability" section of the license).

The program can irreversibly delete recordings on the receiver. Always check that the copy is complete and playable before deleting. No liability is accepted for data loss or damage caused by using the program.

This manual is not legal advice.

### Trademarks and copyright

- The program is intended for **private use** with your own receiver and your own recordings.
- Whether and to what extent recordings may be copied, passed on or published is governed by copyright law, not by this program.
- "TechniSat", "DIGIT ISIO" and "Mediaport" are names or trademarks of their respective owners and are mentioned here only to describe compatibility.
- To the best of my knowledge, the program contains no source code taken from the Mediaport software.
- This project has no official connection to TechniSat or any other trademark holder mentioned.

### Development and code origin

This program was developed with substantial help from AI tools. I guided the development, defined the requirements, and adapted and reviewed the generated source code.
Care was taken, to the best of my knowledge, not to knowingly and without authorization include third-party copyrighted source code.
Because the development was partly AI-assisted, the origin of every individual piece of code cannot be traced with certainty, and complete freedom from third-party rights cannot be guaranteed.
If rights holders believe that parts of this project infringe their copyright or other rights, I ask them to notify me, stating the affected content and the rights claimed (e.g. via my GitHub profile).
I will review such notices promptly and, where appropriate, remove or replace the affected content or temporarily suspend the publication until the matter is resolved.
Thank you for respecting the rights of others.

---

Required Notice: Copyright (c) 2026 Blade-1981 (https://github.com/Blade-1981)

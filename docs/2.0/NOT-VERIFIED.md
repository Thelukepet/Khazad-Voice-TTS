# Not verified in this environment

The work machine has no Windows, no GPU, no speakers and no game. This list grows with each ticket. Each entry says what
to do and what you should see.

## Baseline claims that need your machine

1. **One-click install with CPU voices (issues #44 and #47).** Proven on Linux with the same `uv` steps, not on Windows.
   - Install v3.1.0 in a fresh folder, choose CPU Only, start Retail with engine 1.
   - Expected: the window closes after `No module named pip`, or shows an error from `torch.jit`.
2. **Display scaling at 125% or 150%.** Solved another way in ticket #9: the program no longer asks Windows for the size
   of the screen, but uses the size of the screenshot. See 30.
3. **Ultrawide, and 4K without UI scaling.** See 30.
4. **OmniVoice with `Race of Man`, `Men` and similar NPCs.** The code sends them to the narrator voice.
   - In GPU mode talk to such an NPC and read the `Cloning [...]` log line.
5. **The v3.1.0 `.exe` and Windows Defender (issue #48).** The file was not downloaded or scanned.

## Ticket #2: tests

The tests replace the parts below, so they say nothing about them. Nothing in the program changed. These are checks of
today's version that are worth doing once, to compare with later tickets.

6. **Real mouse, keyboard, sound and voices.** Tests use stand-ins for all of them, also for Kokoro and OmniVoice.
   - Start Echoes, middle click with a quest open, and press F12 while it speaks.
   - Expected: it reads, and the sound stops at once. The same NPC does not start again within 2 seconds.
7. **Drawing the box in static calibration.** Tests give the box directly.
   - Run `Windows\calibrate_static.bat`, draw a box and press SPACE.
   - Expected: full screen picture, then the question for a read key.
8. **The start scripts and the installer window.** Tests run the update step on Linux with a small stand-in download.
   - Start each `.bat` file in the `Windows` folder once. Expected: the mode or window in its name opens.
   - Press Update in the installer on a copy of your install folder that has an own voice in `data\reference_audio`.
   - Expected: the voice is still there. With 3.x the calibration templates are gone (D1); see 17 for 2.0.
9. **The tests on Windows.** They ran on Linux only.
   - Run `uv run --with pytest pytest` in the project folder.
   - Expected: no failures. Tests that need Tesseract are skipped when it is not installed.

## Ticket #3: folders

On all 38 screenshots the old and the new code gave exactly the same result. These parts could not be compared here:

10. **The start scripts on Windows.** They were not changed, and still start `main.py`.
    - Start each `.bat` file in the `Windows` folder once. Expected: the mode or window in its name opens.
11. **OmniVoice on your graphics card.** Its voice choice moved to `khazad/voices/cloned_voices.py`. The model was replaced
    by a stand-in here.
    - Start Retail with engine 2 and click an NPC. Expected: `Cloning [...]` in the log, and the same voice as before.
12. **Update from 3.x with the released installer.** Tested with a small stand-in download.
    - Press Update on a copy of your install folder. Expected: a new folder `khazad`. The old folder `src` stays and is no
      longer used. You can delete it.
13. **Drawing the box on Linux.** `Linux/calibrate_static.sh` could not start at all before, because it ran a file inside
    `src` directly. It now uses `main.py --calibrate static`, like Windows. Here it ran up to the screenshot.

## Ticket #4: safe saving

Checked here with the real 3.x code on Linux: voices from both engines, then an update to 2.0. Not checked:

14. **Saving on Windows while another program has the file open.** A virus scanner or editor can hold a file for a moment.
    The program then tries again for a second. A broken file that is open elsewhere is copied instead of renamed. Here that refusal was only imitated.
    - Open `%USERPROFILE%\.khazad-voice-tts\config.ini` in Notepad and save something in Voice Lab.
    - Expected: `Saved in ...`, and the new value is in the file when you open it again.
15. **Your own voice memory, in both engines.** Make a copy of `%USERPROFILE%\.khazad-voice-tts` first.
    - Start Retail with engine 1 and click an NPC you know. Close, start again, click the same NPC.
    - Expected: the same voice both times. Files `npc_memory_retail_kokoro.json` and `npc_memory_retail_omnivoice.json`.
    - Start with engine 2. Expected: OmniVoice voices are kept from now on, also after using engine 1.
16. **A name with accents in settings from 3.x on Windows.** Old files use the Windows character set, new files UTF-8.
    - Update with a character name such as `Lúthien`. Expected: the name is still right in `config.ini`.

## Ticket #5: your own files

Checked here on Linux with real installs of 3.0.1 and 3.1.0, and with the update code of those versions. Not checked:

17. **The first start after an update on Windows.** Make a copy of your install folder and of
    `%USERPROFILE%\.khazad-voice-tts` first.
    - Press Update in the 3.x installer once 2.0 is on GitHub `main`, and start Retail.
    - Expected: `Copied your retail calibration`, and `Copied ... voices` if you have own voices. `templates`, `voices` and
      `npc_manual.csv` are in the user folder. NPCs you know keep their voice. A second start copies nothing.
18. **A Windows user name with an accent, such as `Zoë`.** Calibration is now below the user folder, and OpenCV cannot open
    such paths on Windows. The program reads the file itself now. Here that was only imitated.
    - Calibrate in Voice Lab as such a user and start Retail. Expected: the quest window is found.
19. **Own voices with OmniVoice on your graphics card.** Only the choice of the recording was checked.
    - Save a voice in Voice Lab, choose it as narrator, and start with engine 2. Expected: the narrator has that voice.

## Ticket #6: one reader

Checked here on all 38 screenshots: the same text is spoken as before, and Voice Lab shows that text. Not checked:

20. **A real Echoes title in red or blue.** All screenshots have titles in light colours. The title of one was recoloured for the
    test.
    - Open a quest far above or below your level in Echoes, take a screenshot, and run it in the Screenshot Tester.
    - Expected: `Recognized quest` shows the right title, if that quest is in the database.
21. **A screen grab that fails on Windows.** Here the failure was imitated.
    - Start Echoes, lock Windows with Win+L, unlock, and middle click with a quest open.
    - Expected: it reads. If a grab fails, the log says `Could not take a screenshot` and the next click works.
22. **The time until Echoes speaks.** Reading the title now takes four OCR passes instead of one, as in retail.
    - Middle click with a quest open, in 3.x and in 2.0. Expected: no delay that you notice.

## Ticket #7: quests that share a title

Checked here: all texts of all 1,307 quests with a shared title, also with 3% of the letters misread, and the 38 screenshots.
Not checked:

23. **Such a quest in the game.** One retail screenshot shows one ("Prologue, Chapter 2: Skills of an Adventurer", where each class
    has its own text). 3.x spoke the text for a Mariner to a Rune-keeper.
    - Open a quest whose title comes back in several chapters or versions, and compare the speech with the window.
    - Expected: the words on the screen. The log says `Source: OfflineDB (9x%)`.
24. **Several NPCs with the same text, retail.** The plugin has to give the name of the NPC that was clicked.
    - Example: "Venturing Forth" from Santtu, Valtteri or Eija. Expected: the voice of the one you clicked.
25. **Echoes quests that were reworded.** Only 14 screenshots, all from the dwarf start area.
    - Expected: always the words on the screen. Junk in front of it is removed since ticket #8.

## Ticket #8: clean spoken text

Checked here: all 106,011 database texts and the 38 screenshots. Not checked:

26. **Echoes outside the dwarf start area.** All 14 screenshots are from there, at one screen size.
    - Read some quests elsewhere, also one with several objectives. Expected: nothing before the first word, and no objective.
    - If something is still spoken or missing, keep the screenshot: it shows which rule to change.
27. **A quest with a word for your gender, retail.** No screenshot shows one.
    - Example: "Instance: Hatred of Bear and Man" says `my brother` or `my sister`.
    - Expected: the word on your screen.
28. **A first start without internet on Windows.** Here the missing data was imitated.
    - Rename the folders `nltk_data` in `%APPDATA%` and in the user folder, disconnect, and read a quest.
    - Expected: at most 10 seconds later it reads. The log says `Sentences are split with a simple rule`.
29. **The gender setting in your own settings.** Checked here in a browser and with tests.
    - Start as usual. Expected: no new question. Voice Lab, tab Configuration, has `Gender (optional)`.

## Ticket #9: any screen size

Checked here with your 38 screenshots in seven shapes. The larger screens were made by adding a border, the other
interface sizes by resizing. A real game draws its interface sharper than a resized picture.

30. **A real ultrawide or 4K screen, and Windows display scaling.** No calibration is needed first.
    - Start Retail and click a quest NPC. Or upload a screenshot in Voice Lab, tab Screenshot Tester.
    - Expected: it reads. At an unusual size the log says once `Looking for the quest window at every size` and then
      `Interface size on a ... screen`. The next quest is read without that.
31. **Your own calibration.** It is tried first, as before.
    - Start Retail with your calibration in place. Expected: quests are read, and no `screen_scales.json` in the user folder.
32. **Another interface size in the game.** Change the UI scale in the options of the game and restart Khazad.
    - Expected: the first quest takes some seconds longer, the next one does not.
33. **Sensitivity in Echoes.** The slider in Voice Lab now works there too. If you lowered it for Retail, Echoes also accepts
    weaker matches from now on.
    - With a low setting at an unusual size, the first quest takes some seconds. After a change of the interface size,
      calibrate again if you had calibrated: at a low setting the old templates can still seem to fit.

## Ticket #10: Script.log and the game plugin

Checked here: the watcher on real files, and the plugin in Lua 5.1 with a stand-in for the game. Not checked:

34. **The new plugin in the game.** Start Retail once with the old plugin installed, then restart the game.
    - Expected in Khazad: `The game plugin in ... was updated`, only the first time.
    - Click an NPC, then click away. Expected in `Script.log`: one line, `KhazadNPC: <name>`, and nothing for the click away.
35. **Between the update and the restart of the game.** The old plugin still runs then.
    - Expected: quests are read as before.
36. **Clearing `Script.log` under Windows while Khazad and the game run.** Empty it in Notepad, or delete it.
    - Expected: the next NPC is read. If the game keeps the file locked, Windows refuses; that is fine.
37. **A Documents folder in OneDrive or on another drive.** Use "Install LOTRO Plugin" in the menu.
    - Expected: the path it shows is in the Documents folder that the game uses.
    - If Documents moved from one drive to another and the old game folder is still there, Khazad keeps the old path. It
      cannot tell that from a path you chose. Remove the line `plugin_script_log_path` from `config.ini` then.
38. **Processor use under Windows.** Look at Khazad in Task Manager while it waits. Expected: about 0%.
39. **Going back to 3.x.** It does not know the mark and takes `KhazadNPC: Dori` for a name, so the voice can be wrong.
    - Use "Install LOTRO Plugin" of 3.x after going back, and restart the game.

## Ticket #11: your own keys, and the late window

Checked here: all three modes with imitated keys and mouse buttons, and Voice Lab in a browser. Not checked:

40. **Your keys while the game has the focus.** In Voice Lab, tab Configuration, choose `f7` to read in Retail and `f8` to
    stop, and restart Khazad.
    - Open a quest in the game and press F7. Expected: it reads. F8 stops it.
    - Try a side button of your mouse too: `mouse4` or `mouse5`.
    - If nothing happens and the game runs as administrator, start Khazad as administrator too: Windows can hide keys then.
41. **A quest from a list.** In Retail click an NPC with several quests, wait 5 seconds, then pick one.
    - Expected: it is read within about 3 seconds after the window opens.
    - Click an NPC without a quest and then another one with a quest. Expected: the second is read right away.
42. **Automatic reading off.** Turn it off in Voice Lab and start Retail.
    - Expected: clicking an NPC reads nothing. The read key reads, with the voice of the NPC you clicked last.
43. **After an old static calibration.** With settings from 3.x where you calibrated static mode, start Retail.
    - Expected: it finds the window by itself, and says that Static mode uses the box.
    - Start Static. Expected: the box is read with the key you chose at that calibration.
44. **Stop and read again quickly.** Press the stop key during a long quest, and the read key right after it.
    - Expected: the sound stops, and the quest starts again from the top. Try it with OmniVoice too: it may first finish
      the sentence it is making, so a short wait is normal.

## Ticket #12: a fitting voice for every people

Checked here: the choice of voice for all 6,373 NPCs with both engines, and the nameplates in 13 screenshots. Not checked:

45. **OmniVoice with your own voice memory.** Start Retail with the GPU and click an NPC that always had the narrator voice,
    for example in Rohan or Gondor.
    - Expected: it now has a voice for a man or a woman, and keeps it after a restart. NPCs with another voice keep theirs.
46. **Nameplates in Echoes at your own interface size.** Read a quest of an NPC with a short name (Dori) and of a trainer,
    whose nameplate has a second line.
    - Expected: the log says `NPC Name:` with the right name.
47. **Echoes without a nameplate.** Read a quest while the name box shows no name. Expected: the narrator voice, unless the
    quest text in the database tells who speaks.

## Ticket #13: speech that fails

Checked here: Kokoro on the CPU with torch 2.12 and 2.16, with imitated errors, silence and a hang, and Kokoro taking over
when the OmniVoice package is missing. OmniVoice itself was imitated. Not checked:

48. **OmniVoice on your graphics card.** Start Retail with the GPU and let it read a long quest.
    - Expected: it speaks as before, without `Not spoken:` in the window.
49. **OmniVoice that cannot start.** Fill the memory of the graphics card first, for example with a game on high settings.
    - Expected: Khazad starts with Kokoro, and `[PLEASE NOTE]` in the window says why.
50. **A slow PC.** One piece of speech may take 120 seconds. After that Khazad skips the rest of the text and says so.
    - Try OmniVoice without a graphics card if you can. If normal speech takes longer than that, the limit is too low.
51. **No sound device.** Turn off all output devices in Windows and read a quest.
    - Expected: `Not spoken:` with the reason, and after three times the rest of the text is skipped. Turn a device on again
      and read another quest. If it stays silent, restart Khazad: the sound package may keep its old device list.
52. **The repair commands under Windows.** Only when Khazad says that the English language model is missing: copy the two
    commands from the window into a command window (cmd). Expected: Khazad starts after that. In PowerShell a line that
    starts with a quoted path needs `& ` in front of it.

## Ticket #14: the check command

Checked here: the whole check on Linux with Kokoro, also without internet, and with parts broken on purpose. There is no
sound device here, so playing was only imitated. Not checked:

53. **The check on your Windows PC.** In the folder of Khazad run `venv\Scripts\python.exe main.py --check`.
    - Expected: `OK` for every part, and you hear one sentence. `echo %ERRORLEVEL%` right after it says 0.
    - Your Windows user name and character name are nowhere in the text. The home folder is `%USERPROFILE%`.
54. **With your graphics card.** Run it with `--device gpu`.
    - Expected: `OmniVoice (GPU) made ... seconds of speech`, and you hear it. Turn the internet off and run it again:
      the same.
55. **Tesseract somewhere else.** With Tesseract on the PATH but not in `Program Files`, and `tesseract_cmd = auto`.
    - Expected: the check finds it.

## Ticket #15: fixed versions

Checked here, on Linux without a graphics card: new environments with the commands of the 3.x installer (torch 2.16) and with
the fixed list (torch 2.12, 2.11 and 2.5.1) speak a sentence with Kokoro. For all four graphics choices the list fits together
on Windows and Linux, but the CUDA versions were not installed. Not checked:

56. **A new installation on Windows with your graphics card.** Take the 2.0 folder and run `Windows\install.bat` with choice 2.
    - Expected: it ends without `[ERROR]`. After that `venv\Scripts\python.exe main.py --check --device gpu` says `OK` for
      Packages and Speech, and you hear OmniVoice.
    - The same with choice 3 (CUDA 12.8), and with choice 1 if you know someone with an old driver.
57. **Update with the released 3.x installer.** Only possible when 2.0 is on GitHub `main`, because that installer downloads it
    from there. Press Update in an installed 3.1.0.
    - Expected: Khazad starts and speaks. This installer takes the newest torch: 2.14.1 for CUDA 12.6 today. OmniVoice with
      that version was not tried.
58. **The new Windows program.** Build it with `python installer/build_installer.py` and install to an empty folder. It
    downloads GitHub `main` too, so this also has to wait until 2.0 is there.
    - Expected: the steps count to 7, and a failed package now stops the installation with a message.
59. **Transcribe in Voice Lab with OmniVoice.** Add a voice recording without text and make a preview.
    - Expected: OmniVoice writes out the recording itself, also without FFmpeg.

## Ticket #16: one set of install steps

Checked here: `Linux/install.sh` from an empty folder to a sentence on the CPU, again over that installation, and without
internet. The code of the `.exe` behind its windows ran on Linux with the real uv. Its windows only ran with an imitation, and
the `.bat` files did not run at all. Not checked:

60. **`Windows\install.bat`.** Run it in a folder without `venv`.
    - Expected: it names your graphics card and suggests a choice, counts to 7, speaks a sentence and says
      `INSTALLATION COMPLETE!`. Four shortcuts are on the desktop, also when OneDrive keeps your desktop.
    - Run it once more: it keeps the environment and is done in a few minutes.
61. **A wrong Python on Windows.** On a PC with only Python 3.13. Expected: it stops at once and says that 3.12 is needed.
62. **`Windows\configure.bat` and `Windows\check.bat`.** Expected: Voice Lab opens without an error about `LAB` or `pip`. When
    FFmpeg is missing, answer `y` once and `n` once. After `n`, Voice Lab still opens.
63. **The windows of the new `.exe`.** Build it with `python installer/build_installer.py --clean`. It downloads GitHub `main`, so
    before the release change `SOURCE_URL` in `installer/bootstrap.py` to the zip of a place that has 2.0.
    - A new folder: the log shows the steps, and the last window has the launch buttons.
    - Rename `C:\Program Files\Tesseract-OCR` first: the last window says `Installed, But Not Ready Yet`. Put the name back and
      press Check Again.
    - Press Cancel during the PyTorch download: it stops within seconds. Look in Task Manager that no `uv.exe` is left.
    - Choose a folder with other files, such as Documents itself: it is refused with a message.
    - Press Update after an installation with CPU only: it stays CPU only.
64. **Update a real 3.1.0 with the new `.exe`** (with the changed `SOURCE_URL` of step 63). Expected: your own voices and
    calibration work, and the graphics choice is the one you had.
65. **A release.** After the next tag `v*`, look at the release on GitHub. Expected: `Khazad-Voice-Setup.exe.sha256` is there, and
    `certutil -hashfile Khazad-Voice-Setup.exe SHA256` gives the same text.

## Ticket #17: a smaller download and a tidy repo

Checked here: the Linux launchers, the zip that `git archive` makes, and Khazad started from that zip. The `.bat` files were only
read by tests, because there is no Windows here. Not checked:

66. **The start files on Windows.** Double-click `start_lotro.bat`, `start_eoa.bat`, `start_static.bat`, `calibrate_static.bat`,
    `configure.bat` and `check.bat`.
    - Expected: the three start files ask for `1` or `2`. With `2`, the log says that voice mix is on.
    - Rename `venv` for a moment: each file says that the environment was not found, waits for a key and closes.
    - Close Khazad with Ctrl+C: Windows may ask to end the batch file. That is normal.
67. **The download from GitHub.** When 2.0 is on GitHub `main`, press Code, Download ZIP. Expected: about 130 MB instead of about
    370 MB, without the folders `experiments` and `tests`. GitHub documents that it follows `.gitattributes`.
68. **The tests on GitHub.** They now run on Windows and Linux for each push to `main` and each pull request into it. Look at
    the first run. Expected: two green jobs, `Tests on windows-latest` and `Tests on ubuntu-latest`. The commands of the Linux job
    worked here in a new environment, but this whole suite never ran on Windows.
69. **The icon in the Linux menu.** After `./Linux/install.sh`, look for Khazad in the menu of your desktop. Expected: three entries
    with the Khazad logo.

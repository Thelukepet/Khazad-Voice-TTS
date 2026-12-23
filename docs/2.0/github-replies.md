# Reply drafts for GitHub

For Luke to edit and post. Do not post before the fixes are released.

## #47 Engine Kokoro not found

> Thanks for reporting this. I found two causes. The installer did not use fixed package versions, so new installs could
> get versions that do not work together. It also said "complete" when a package had failed. The next version installs
> tested versions, checks that the voices load before it finishes, and shows an error when no sound could be made.
>
> If it still fails after that, start Khazad, choose "Check Khazad" in the menu and paste the text here.

## #46 Hotkeys, auto-trigger and capture resolution

> Thank you for the detailed report. You were right: the key you chose was saved but never used. In the next version you
> choose a read key and a stop key, and you can turn automatic reading off, in the configuration page or in `config.ini`.
> F7 and F8 work. Retail and static mode no longer change each other, and the quest window is found at 4K without
> calibration in my tests with enlarged screenshots. I could not test on a real 4K screen, so I would like to hear how it goes.

## #31 Configuration issues and playback not always starting

> Thanks, the log helped. Khazad looked for only 3 seconds after your click, so a quest that you first pick from a list
> came too late. It now looks for 10 seconds, and you can also choose a key that reads the open window. You no longer need
> to edit code for another `Script.log`: set `plugin_script_log_path` in `config.ini`. Tesseract is found on the PATH.

## #48 Defender warning on 3.1.0

> Thanks for being careful, please keep Defender on. I cannot promise yet that this is a false alarm. The installer is
> a small unsigned program that downloads Python and the app, and such programs are often flagged. I will scan the exact
> file and send it to Microsoft for review. The next installer uses fixed, checked downloads and comes with a checksum.
> Until then you can install from the source code with `Windows/install.bat`.

Before posting: scan the released file and submit it at https://www.microsoft.com/wdsi/filesubmission.

## #44 Closes after opening

> Thanks for reporting this. A likely cause: Kokoro needs an English language model that the installer did not install.
> When it could not download that itself, the program closed without a message. The next version says what is missing and
> how to repair it. If it still closes, run `main.py --check` in a command window and paste the text here.

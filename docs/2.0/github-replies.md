# Reply drafts for GitHub

For Luke to edit and post. Do not post before the fixes are released.

## #47 Engine Kokoro not found

> Thanks for reporting this. I found two causes. The installer did not use fixed package versions, so new installs could
> get versions that do not work together. It also said "complete" when a package had failed. The next version installs
> tested versions, checks that the voices load before it finishes, and shows an error when no sound could be made.
>
> If it still fails after that, please send the text from the installer window and tell me CPU or GPU.

## #48 Defender warning on 3.1.0

> Thanks for being careful, please keep Defender on. I cannot promise yet that this is a false alarm. The installer is
> a small unsigned program that downloads Python and the app, and such programs are often flagged. I will scan the exact
> file and send it to Microsoft for review. The next installer uses fixed, checked downloads and comes with a checksum.
> Until then you can install from the source code with `Windows/install.bat`.

Before posting: scan the released file and submit it at https://www.microsoft.com/wdsi/filesubmission.

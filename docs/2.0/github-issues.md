# GitHub issues, read on 2026-12-22

48 numbers: 29 issues (2 open, 27 closed) and 19 pull requests, all closed. Nothing was posted to GitHub.
IDs such as A1 refer to [AUDIT.md](AUDIT.md).

## Open

| Issue | What they see | Finding | Plan for 2.0 |
|---|---|---|---|
| #47 | `No module named 'kokoro'`; another user hears nothing on OmniVoice | A2 and A4 explain a half-finished install, A5 and A6 the silence. Their logs would be needed to be sure | Pinned install, a check at the end, spoken errors made visible |
| #48 | Defender flags the 3.1.0 installer as `Bearfoos.B!ml` | Not proven either way. The installer is new, unsigned, and downloads unpinned files | Pin and check downloads, publish checksums. Signing is decision 3 for Luke |

## Closed, but the cause is still in the code

| Issue | Finding |
|---|---|
| #46 Hotkeys, auto-reading, 4K | C1 to C4: chosen key ignored, static mode does not switch, large screens not found |
| #44 Closes after opening | A1 fits exactly; the screenshot in the issue was not opened |
| #42 One-click problems | A7: the `&` and `pip` faults are still in `configure.bat`. A3: came from one `nltk` version |
| #43 FPS drop on GPU | C5 may add to it. Not reproduced |
| #41 Wrong text for "Separate Ways" | B1: seven quests share that title and only one is reachable |
| #37 Long install trouble | Wrong Python and wrong CUDA for a GTX 1070; `install.bat` accepts any Python version |
| #31 Playback does not always start | C8: only the first 3 seconds after the click are checked |
| #12, #6 Reads chat, repeats | C7 |
| #21 Says "ore" for "orc" | B5: the fix turned real ore into orcs, and missed "Ores". Both fixed in ticket #8 |

## Closed and fixed or not a program fault

#1, #7, #8, #13, #15, #17, #18, #20, #22, #23, #25, #28, #39, #40. #1, #7, #8 and #15 were set-up or detection cases that C1,
C2 and C6 may still cause for others.

## Wishes

| Issue | Wish | Status |
|---|---|---|
| #46 | One key to read, one key to stop, automatic reading off | To discuss in the grilling |
| #45 | Older or lower Kokoro narrator | Voices cannot change pitch; choosing the Kokoro narrator is possible |
| #30 | Simple command line, data in the home folder, Linux package | First two mostly done; AppImage is out of scope for now |
| #5 | Linux support | Done |

## Versions out there

Installer downloads: v3.0.1 232 times, v3.1.0 146 times. The installer in this repo updates from
GitHub `main`, so 2.0 has to work on top of existing installs.
